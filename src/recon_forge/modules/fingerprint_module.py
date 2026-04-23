"""Phase 4 — detect server / CMS / framework technologies from HTTP responses."""

from __future__ import annotations

import asyncio
import re

from bs4 import BeautifulSoup

from recon_forge.core.context import ReconContext
from recon_forge.core.factory import register
from recon_forge.core.models import Host, Phase
from recon_forge.core.module_base import BaseModule
from recon_forge.utils.http import AsyncHttpClient

# Minimal built-in fingerprint set. Production users should replace this with a
# Wappalyzer JSON database — hook point is :func:`_load_fingerprints`.
_HEADER_FINGERPRINTS: dict[str, list[tuple[str, re.Pattern[str]]]] = {
    "server": [
        ("Nginx", re.compile(r"nginx", re.I)),
        ("Apache", re.compile(r"apache", re.I)),
        ("Microsoft-IIS", re.compile(r"iis", re.I)),
        ("Cloudflare", re.compile(r"cloudflare", re.I)),
        ("LiteSpeed", re.compile(r"litespeed", re.I)),
        ("Envoy", re.compile(r"envoy", re.I)),
        ("Caddy", re.compile(r"caddy", re.I)),
    ],
    "x-powered-by": [
        ("PHP", re.compile(r"php", re.I)),
        ("ASP.NET", re.compile(r"asp\.net", re.I)),
        ("Express", re.compile(r"express", re.I)),
        ("Next.js", re.compile(r"next\.js", re.I)),
    ],
    "x-generator": [
        ("Drupal", re.compile(r"drupal", re.I)),
    ],
    "set-cookie": [
        ("WordPress", re.compile(r"wordpress_", re.I)),
        ("Laravel", re.compile(r"laravel_session", re.I)),
        ("Django", re.compile(r"sessionid|csrftoken", re.I)),
        ("Java Servlet", re.compile(r"JSESSIONID", re.I)),
        ("Shopify", re.compile(r"_shopify_", re.I)),
    ],
}

_HTML_FINGERPRINTS: list[tuple[str, re.Pattern[str]]] = [
    ("WordPress", re.compile(r"wp-content|wp-includes", re.I)),
    ("Drupal", re.compile(r"Drupal\.settings|/sites/default/files", re.I)),
    ("Joomla", re.compile(r"/media/jui/|com_content", re.I)),
    ("Next.js", re.compile(r"__NEXT_DATA__", re.I)),
    ("React", re.compile(r"data-reactroot|__reactContainer", re.I)),
    ("Vue.js", re.compile(r"v-app|data-v-[a-f0-9]+", re.I)),
    ("Angular", re.compile(r"ng-app|ng-controller|ng-version", re.I)),
    ("Shopify", re.compile(r"cdn\.shopify\.com", re.I)),
    ("Magento", re.compile(r"Mage\.Cookies|/skin/frontend/", re.I)),
]

_META_GENERATOR_CMS: list[tuple[str, re.Pattern[str]]] = [
    ("WordPress", re.compile(r"WordPress", re.I)),
    ("Drupal", re.compile(r"Drupal", re.I)),
    ("Joomla", re.compile(r"Joomla", re.I)),
    ("Ghost", re.compile(r"Ghost", re.I)),
    ("Hugo", re.compile(r"Hugo", re.I)),
]


@register
class FingerprintModule(BaseModule):
    name = "fingerprint"
    phase = Phase.FINGERPRINTING

    async def run(self, ctx: ReconContext) -> None:
        live = ctx.live_hosts()
        if not live:
            self.log.info("No live hosts to fingerprint")
            return

        async with AsyncHttpClient(ctx.config.http) as client:
            await asyncio.gather(*(self._fingerprint(h, client) for h in live))

    async def _fingerprint(self, host: Host, client: AsyncHttpClient) -> None:
        url = self._preferred_url(host)
        if not url:
            return
        try:
            resp = await client.get(url)
        except Exception as exc:
            self.log.debug("fingerprint GET %s failed: %s", url, exc)
            return

        host.headers.update({k.lower(): v for k, v in resp.headers.items()})

        for header, rules in _HEADER_FINGERPRINTS.items():
            if (value := host.headers.get(header.lower())) is not None:
                for tech, pattern in rules:
                    if pattern.search(value):
                        host.technologies.add(tech)

        body = resp.text(errors="replace")
        for tech, pattern in _HTML_FINGERPRINTS:
            if pattern.search(body):
                host.technologies.add(tech)

        try:
            soup = BeautifulSoup(body, "lxml")
        except Exception:
            soup = BeautifulSoup(body, "html.parser")

        generator = soup.find("meta", attrs={"name": re.compile(r"^generator$", re.I)})
        if generator and generator.get("content"):
            content = str(generator["content"])
            for tech, pattern in _META_GENERATOR_CMS:
                if pattern.search(content):
                    host.technologies.add(tech)
            host.http["generator"] = content

        if title := soup.title:
            host.http.setdefault("title", title.get_text(strip=True))

    @staticmethod
    def _preferred_url(host: Host) -> str | None:
        probes = host.http.get("probes") or []
        for probe in probes:
            if url := probe.get("url"):
                return str(url)
        return f"https://{host.hostname}"
