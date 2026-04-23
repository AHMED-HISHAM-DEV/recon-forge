"""BinaryEdge API integration (requires ``BINARYEDGE_API_KEY``)."""

from __future__ import annotations

import json
import logging

from recon_forge.utils.http import AsyncHttpClient

log = logging.getLogger(__name__)


async def query_binaryedge_subdomains(
    domain: str, api_key: str, client: AsyncHttpClient
) -> set[str]:
    url = f"https://api.binaryedge.io/v2/query/domains/subdomain/{domain}"
    try:
        resp = await client.get(url, headers={"X-Key": api_key})
    except Exception as exc:
        log.warning("binaryedge query failed for %s: %s", domain, exc)
        return set()
    if resp.status != 200:
        return set()
    try:
        payload = json.loads(resp.text())
    except json.JSONDecodeError:
        return set()
    return {
        str(evt).strip().lower().rstrip(".")
        for evt in payload.get("events", [])
        if isinstance(evt, str)
    }
