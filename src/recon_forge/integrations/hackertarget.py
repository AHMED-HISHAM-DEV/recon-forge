"""HackerTarget's free hostsearch API."""

from __future__ import annotations

import logging

from recon_forge.utils.http import AsyncHttpClient

log = logging.getLogger(__name__)


async def query_hackertarget(domain: str, client: AsyncHttpClient) -> set[str]:
    url = "https://api.hackertarget.com/hostsearch/"
    try:
        resp = await client.get(url, params={"q": domain})
    except Exception as exc:
        log.warning("hackertarget query failed for %s: %s", domain, exc)
        return set()
    if resp.status != 200:
        return set()
    text = resp.text()
    if text.startswith("error") or "API count exceeded" in text:
        return set()
    found: set[str] = set()
    for line in text.splitlines():
        host = line.split(",", 1)[0].strip().lower()
        if host and (host == domain or host.endswith("." + domain)):
            found.add(host)
    return found
