"""AlienVault OTX passive DNS."""

from __future__ import annotations

import json
import logging

from recon_forge.utils.http import AsyncHttpClient

log = logging.getLogger(__name__)


async def query_otx(domain: str, client: AsyncHttpClient) -> set[str]:
    url = f"https://otx.alienvault.com/api/v1/indicators/domain/{domain}/passive_dns"
    try:
        resp = await client.get(url)
    except Exception as exc:
        log.warning("otx query failed for %s: %s", domain, exc)
        return set()
    if resp.status != 200:
        return set()
    try:
        payload = json.loads(resp.text())
    except json.JSONDecodeError:
        return set()
    found: set[str] = set()
    for record in payload.get("passive_dns", []):
        host = (record.get("hostname") or "").strip().lower().rstrip(".")
        if host and (host == domain or host.endswith("." + domain)):
            found.add(host)
    return found
