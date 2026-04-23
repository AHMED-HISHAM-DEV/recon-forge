"""Wayback Machine CDX API for historical subdomain discovery."""

from __future__ import annotations

import json
import logging
from urllib.parse import urlparse

from recon_forge.utils.http import AsyncHttpClient

log = logging.getLogger(__name__)


async def query_wayback(domain: str, client: AsyncHttpClient) -> set[str]:
    url = "https://web.archive.org/cdx/search/cdx"
    params = {
        "url": f"*.{domain}/*",
        "output": "json",
        "fl": "original",
        "collapse": "urlkey",
        "limit": "10000",
    }
    try:
        resp = await client.get(url, params=params)
    except Exception as exc:
        log.warning("wayback query failed for %s: %s", domain, exc)
        return set()
    if resp.status != 200 or not resp.body:
        return set()
    try:
        rows = json.loads(resp.text())
    except json.JSONDecodeError:
        return set()
    if not rows or len(rows) < 2:
        return set()
    found: set[str] = set()
    for row in rows[1:]:
        raw = row[0] if row else ""
        host = urlparse(raw).hostname
        if host and (host == domain or host.endswith("." + domain)):
            found.add(host)
    return found
