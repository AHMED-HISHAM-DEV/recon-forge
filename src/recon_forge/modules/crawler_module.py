"""Phase 5 — lightweight crawler that pulls JS files, endpoints and hidden params."""

from __future__ import annotations

import asyncio
import re
from collections import deque
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from recon_forge.core.context import ReconContext
from recon_forge.core.factory import register
from recon_forge.core.models import Host, Phase
from recon_forge.core.module_base import BaseModule
from recon_forge.utils.http import AsyncHttpClient, HttpResponse

# Endpoint + parameter extraction from inline JS and static JS files. These
# regexes are intentionally conservative — the crawler is for lead generation,
# not a dedicated secrets scanner.
_ENDPOINT_RE = re.compile(r"""(?<![A-Za-z0-9_])(?:['"])([/][A-Za-z0-9_\-./?=&%]{2,200})(?:['"])""")
_FULL_URL_RE = re.compile(r"""https?://[A-Za-z0-9_.\-]+(?:[/?#][^'" )<>]*)?""")
_PARAM_RE = re.compile(r"""[?&]([A-Za-z_][A-Za-z0-9_]{1,40})=""")
_HIDDEN_INPUT_RE = re.compile(
    r"""<input[^>]+type=['"]hidden['"][^>]+name=['"]([A-Za-z_][A-Za-z0-9_\-]{0,60})['"]""",
    re.I,
)


@register
class CrawlerModule(BaseModule):
    name = "crawler"
    phase = Phase.CRAWLING

    async def run(self, ctx: ReconContext) -> None:
        live = ctx.live_hosts()
        if not live:
            self.log.info("No live hosts to crawl")
            return
        cfg = ctx.config.crawler
        semaphore = asyncio.Semaphore(cfg.concurrency)

        async with AsyncHttpClient(ctx.config.http) as client:
            await asyncio.gather(
                *(
                    self._crawl_host(host, client, cfg.max_depth, cfg.max_pages_per_host, semaphore)
                    for host in live
                )
            )

    async def _crawl_host(
        self,
        host: Host,
        client: AsyncHttpClient,
        max_depth: int,
        max_pages: int,
        semaphore: asyncio.Semaphore,
    ) -> None:
        base = self._base_url(host)
        seen: set[str] = set()
        queue: deque[tuple[str, int]] = deque([(base, 0)])
        pages = 0

        while queue and pages < max_pages:
            url, depth = queue.popleft()
            if url in seen:
                continue
            seen.add(url)

            async with semaphore:
                try:
                    resp = await client.get(url)
                except Exception as exc:
                    self.log.debug("crawl %s failed: %s", url, exc)
                    continue

            pages += 1
            if not self._is_html(resp):
                if url.endswith(".js"):
                    self._mine_js(host, resp)
                continue

            body = resp.text(errors="replace")
            self._mine_html(host, body, url)

            if depth >= max_depth:
                continue

            try:
                soup = BeautifulSoup(body, "lxml")
            except Exception:
                soup = BeautifulSoup(body, "html.parser")

            for tag in soup.find_all(["a", "link", "script", "form"]):
                attr = (
                    "href"
                    if tag.name in {"a", "link"}
                    else ("src" if tag.name == "script" else "action")
                )
                target = tag.get(attr)
                if not target:
                    continue
                candidate = urljoin(url, str(target))
                if self._same_origin(candidate, base):
                    if candidate.endswith(".js"):
                        host.js_files.add(candidate)
                        queue.append((candidate, depth + 1))
                    elif urlparse(candidate).path and candidate not in seen:
                        host.endpoints.add(urlparse(candidate).path or "/")
                        queue.append((candidate, depth + 1))

    # ---- extractors ----
    def _mine_html(self, host: Host, body: str, base_url: str) -> None:
        for m in _HIDDEN_INPUT_RE.finditer(body):
            host.parameters.add(m.group(1))
        for m in _PARAM_RE.finditer(body):
            host.parameters.add(m.group(1))
        for m in _ENDPOINT_RE.finditer(body):
            host.endpoints.add(m.group(1))
        for m in _FULL_URL_RE.finditer(body):
            parsed = urlparse(m.group(0))
            if parsed.hostname and parsed.hostname.endswith(urlparse(base_url).hostname or ""):
                host.endpoints.add(parsed.path or "/")

    def _mine_js(self, host: Host, resp: HttpResponse) -> None:
        host.js_files.add(resp.final_url or resp.url)
        body = resp.text(errors="replace")
        for m in _ENDPOINT_RE.finditer(body):
            host.endpoints.add(m.group(1))
        for m in _PARAM_RE.finditer(body):
            host.parameters.add(m.group(1))

    # ---- helpers ----
    @staticmethod
    def _base_url(host: Host) -> str:
        probes = host.http.get("probes") or []
        for probe in probes:
            if url := probe.get("url"):
                return str(url).rstrip("/") + "/"
        return f"https://{host.hostname}/"

    @staticmethod
    def _is_html(resp: HttpResponse) -> bool:
        return "html" in resp.headers.get("Content-Type", "").lower()

    @staticmethod
    def _same_origin(url: str, base: str) -> bool:
        u, b = urlparse(url), urlparse(base)
        return (u.scheme, u.hostname, u.port) == (b.scheme, b.hostname, b.port)
