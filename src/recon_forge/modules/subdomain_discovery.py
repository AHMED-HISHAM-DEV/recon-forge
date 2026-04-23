"""Phase 2 — Subdomain discovery via CT logs, passive DNS APIs, and permutations.

Strategy, in order:

1. **External tool**: if ``subfinder`` is on PATH we run it first because it
   aggregates dozens of sources we'd otherwise re-implement. Other fallbacks
   still run, so missing results are tolerated.
2. **Certificate Transparency**: crt.sh — free, no API key.
3. **Passive DNS APIs**: HackerTarget, AlienVault OTX, Wayback CDX. Shodan /
   BinaryEdge are added when their API keys are present in the environment.
4. **Permutations**: combine a seed wordlist with already-discovered prefixes
   to brute-force resolve ``<word>.<domain>`` candidates via DNS.
5. **DNS validation**: every candidate is resolved; only those with an A/AAAA
   record survive, and their IPs are attached to the :class:`Host` record.

All sources run concurrently. Results are de-duplicated against the existing
``ctx.hosts`` set and trimmed to ``config.subdomains.max_subdomains``.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable
from pathlib import Path

from recon_forge.core.context import ReconContext
from recon_forge.core.factory import register
from recon_forge.core.models import Host, Phase
from recon_forge.core.module_base import BaseModule
from recon_forge.data import DEFAULT_PERMUTATION_WORDLIST
from recon_forge.integrations.binaryedge import query_binaryedge_subdomains
from recon_forge.integrations.crtsh import query_crtsh
from recon_forge.integrations.hackertarget import query_hackertarget
from recon_forge.integrations.otx import query_otx
from recon_forge.integrations.shodan import query_shodan_subdomains
from recon_forge.integrations.wayback import query_wayback
from recon_forge.utils.cli_tool import run_cli, which
from recon_forge.utils.dns import AsyncDnsResolver
from recon_forge.utils.http import AsyncHttpClient


@register
class SubdomainDiscoveryModule(BaseModule):
    """Discover subdomains of the target root domain."""

    name = "subdomain_discovery"
    phase = Phase.EXPANSION

    async def run(self, ctx: ReconContext) -> None:
        cfg = ctx.config.subdomains
        domain = ctx.target.domain

        candidates: set[str] = set()

        # ---- External tool fallback (runs concurrently with APIs) ----
        external_task = asyncio.create_task(self._run_external_tools(domain, cfg.external_tools))

        # ---- Passive / online sources ----
        async with AsyncHttpClient(ctx.config.http) as client:
            sources: list[tuple[str, Awaitable[set[str]]]] = []
            if cfg.use_crtsh:
                sources.append(("crtsh", query_crtsh(domain, client)))
            if cfg.use_hackertarget:
                sources.append(("hackertarget", query_hackertarget(domain, client)))
            if cfg.use_otx:
                sources.append(("otx", query_otx(domain, client)))
            if cfg.use_wayback:
                sources.append(("wayback", query_wayback(domain, client)))
            if shodan_key := ctx.config.api_key("shodan"):
                sources.append(("shodan", query_shodan_subdomains(domain, shodan_key, client)))
            if be_key := ctx.config.api_key("binaryedge"):
                sources.append(("binaryedge", query_binaryedge_subdomains(domain, be_key, client)))

            results = await asyncio.gather(
                *(self._tag(name, coro) for name, coro in sources),
                return_exceptions=True,
            )
            for result in results:
                if isinstance(result, BaseException):
                    continue
                source_name, hosts = result
                self.log.info("source %s returned %d hosts", source_name, len(hosts))
                for h in hosts:
                    if ctx.target.in_scope(h):
                        candidates.add(h)

        external_hosts = await external_task
        for h in external_hosts:
            if ctx.target.in_scope(h):
                candidates.add(h)

        # ---- Permutations ----
        if cfg.use_permutations:
            perms = await self._permutations(domain, candidates, cfg.permutation_wordlist)
            candidates.update(perms)

        # ---- DNS validation ----
        resolved: list[Host] = await self._validate_dns(candidates, ctx)

        # ---- Cap + persist ----
        resolved = resolved[: cfg.max_subdomains]
        await ctx.upsert_hosts(resolved)
        self.log.info(
            "discovered %d candidate hosts, %d resolved via DNS", len(candidates), len(resolved)
        )

    # ---------- helpers ----------

    @staticmethod
    async def _tag(name: str, coro: Awaitable[set[str]]) -> tuple[str, set[str]]:
        """Tag a source coroutine's result with its name for per-source logging."""
        return name, await coro

    async def _run_external_tools(self, domain: str, tools: list[str]) -> set[str]:
        """Invoke configured external CLIs (subfinder, amass, …) if installed."""
        hosts: set[str] = set()
        for tool in tools:
            path = which(tool)
            if not path:
                self.log.debug("external tool %s not installed, skipping", tool)
                continue
            try:
                if tool == "subfinder":
                    rc, stdout, _ = await run_cli(
                        [path, "-silent", "-all", "-d", domain, "-oJ"], timeout=180
                    )
                    if rc == 0:
                        for line in stdout.splitlines():
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                record = json.loads(line)
                            except json.JSONDecodeError:
                                hosts.add(line.lower())
                                continue
                            if h := record.get("host"):
                                hosts.add(str(h).lower())
                elif tool == "amass":
                    rc, stdout, _ = await run_cli(
                        [path, "enum", "-passive", "-d", domain, "-silent"],
                        timeout=300,
                    )
                    if rc == 0:
                        for line in stdout.splitlines():
                            host = line.strip().split()[0].lower() if line.strip() else ""
                            if host:
                                hosts.add(host)
                else:
                    self.log.debug("no adapter for external tool %s", tool)
            except TimeoutError:
                self.log.warning("%s timed out for %s", tool, domain)
            except Exception:
                self.log.exception("external tool %s failed", tool)
        return hosts

    async def _permutations(
        self,
        domain: str,
        seeds: set[str],
        wordlist_path: Path | None,
    ) -> set[str]:
        words: list[str] = list(DEFAULT_PERMUTATION_WORDLIST)
        if wordlist_path and wordlist_path.exists():
            words += [
                w.strip().lower()
                for w in wordlist_path.read_text().splitlines()
                if w.strip() and not w.startswith("#")
            ]

        # Derive base labels from seeds to permute against.
        base_labels: set[str] = {"", "dev", "staging", "qa", "test", "prod"}
        for seed in seeds:
            if seed.endswith("." + domain):
                prefix = seed[: -(len(domain) + 1)]
                for label in prefix.split("."):
                    if label:
                        base_labels.add(label)

        candidates: set[str] = set()
        for label in base_labels:
            for word in words:
                if label:
                    candidates.add(f"{label}-{word}.{domain}")
                    candidates.add(f"{word}-{label}.{domain}")
                    candidates.add(f"{word}.{label}.{domain}")
                candidates.add(f"{word}.{domain}")
        return candidates

    async def _validate_dns(self, candidates: set[str], ctx: ReconContext) -> list[Host]:
        if not candidates:
            return []
        resolver = AsyncDnsResolver(
            nameservers=ctx.config.dns.resolvers,
            timeout=ctx.config.dns.timeout,
            concurrency=ctx.config.dns.concurrency,
        )

        async def resolve_one(host: str) -> Host | None:
            ips = await resolver.resolve_a_aaaa(host)
            if not ips:
                return None
            return Host(hostname=host, ip_addresses=ips, sources={"subdomain_discovery"})

        results = await asyncio.gather(*(resolve_one(h) for h in candidates))
        return [h for h in results if h is not None]
