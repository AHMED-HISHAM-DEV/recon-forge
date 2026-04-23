"""Phase 3 — probe discovered hosts for live HTTP(S) services.

Prefers the ``httpx`` binary (projectdiscovery) when available because it is
faster and more accurate; otherwise falls back to a built-in aiohttp prober.
"""

from __future__ import annotations

import asyncio
import json

from recon_forge.core.context import ReconContext
from recon_forge.core.factory import register
from recon_forge.core.models import Host, Phase
from recon_forge.core.module_base import BaseModule
from recon_forge.utils.cli_tool import run_cli, which
from recon_forge.utils.http import AsyncHttpClient


@register
class ValidationModule(BaseModule):
    name = "validation"
    phase = Phase.VALIDATION

    async def run(self, ctx: ReconContext) -> None:
        hosts = list(ctx.hosts.values())
        if not hosts:
            self.log.info("No hosts to validate")
            return

        httpx_bin = which("httpx") if ctx.config.validation.prefer_httpx else None
        # projectdiscovery's httpx is a Go binary; python has a similarly-named
        # pip package so we guard against the wrong tool being on PATH.
        if httpx_bin and await self._is_pd_httpx(httpx_bin):
            await self._validate_with_httpx(hosts, httpx_bin, ctx)
        else:
            await self._validate_builtin(hosts, ctx)

    @staticmethod
    async def _is_pd_httpx(path: str) -> bool:
        try:
            rc, out, err = await run_cli([path, "-version"], timeout=5)
        except Exception:
            return False
        blob = (out + err).lower()
        return rc == 0 and "projectdiscovery" in blob

    async def _validate_with_httpx(
        self, hosts: list[Host], httpx_bin: str, ctx: ReconContext
    ) -> None:
        stdin = "\n".join(h.hostname for h in hosts)
        argv = [
            httpx_bin,
            "-silent",
            "-json",
            "-status-code",
            "-title",
            "-tech-detect",
            "-tls-grab",
            "-follow-redirects",
            "-timeout",
            str(int(ctx.config.validation.timeout)),
            "-threads",
            str(ctx.config.validation.concurrency),
        ]
        try:
            rc, stdout, stderr = await run_cli(argv, stdin=stdin, timeout=300)
        except TimeoutError:
            self.log.warning("httpx timed out; falling back to builtin prober")
            await self._validate_builtin(hosts, ctx)
            return
        if rc != 0:
            self.log.warning("httpx exited %d (%s); falling back to builtin", rc, stderr[:200])
            await self._validate_builtin(hosts, ctx)
            return

        for line in stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            host_name = (record.get("host") or record.get("input") or "").lower().rstrip(".")
            key = host_name.lower().rstrip(".")
            host = ctx.hosts.get(key)
            if host is None:
                continue
            host.alive = True
            host.http.setdefault("probes", []).append(record)
            if title := record.get("title"):
                host.http["title"] = title
            if status := record.get("status_code"):
                host.http["status_code"] = status
            if techs := record.get("tech"):
                host.technologies.update(techs)

    async def _validate_builtin(self, hosts: list[Host], ctx: ReconContext) -> None:
        schemes = ("https", "http")
        ports = ctx.config.validation.ports
        semaphore = asyncio.Semaphore(ctx.config.validation.concurrency)

        async with AsyncHttpClient(ctx.config.http) as client:

            async def probe(host: Host) -> None:
                async with semaphore:
                    for scheme in schemes:
                        for port in ports:
                            default = (scheme == "http" and port == 80) or (
                                scheme == "https" and port == 443
                            )
                            netloc = host.hostname if default else f"{host.hostname}:{port}"
                            url = f"{scheme}://{netloc}"
                            try:
                                resp = await client.get(url)
                            except Exception:
                                continue
                            host.alive = True
                            host.ports.add(port)
                            host.http.setdefault("probes", []).append(
                                {
                                    "url": url,
                                    "status": resp.status,
                                    "final_url": resp.final_url,
                                    "elapsed": resp.elapsed,
                                }
                            )
                            host.headers.update({k.lower(): v for k, v in resp.headers.items()})
                            return  # one success per host is enough

            await asyncio.gather(*(probe(h) for h in hosts))
