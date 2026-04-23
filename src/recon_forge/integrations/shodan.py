"""Shodan API integration (requires ``SHODAN_API_KEY``)."""

from __future__ import annotations

import json
import logging

from recon_forge.utils.http import AsyncHttpClient

log = logging.getLogger(__name__)


async def query_shodan_subdomains(domain: str, api_key: str, client: AsyncHttpClient) -> set[str]:
    url = f"https://api.shodan.io/dns/domain/{domain}"
    try:
        resp = await client.get(url, params={"key": api_key})
    except Exception as exc:
        log.warning("shodan query failed for %s: %s", domain, exc)
        return set()
    if resp.status != 200:
        return set()
    try:
        data = json.loads(resp.text())
    except json.JSONDecodeError:
        return set()
    subs: set[str] = set()
    for entry in data.get("data", []):
        sub = entry.get("subdomain")
        if sub:
            subs.add(f"{sub}.{domain}")
        elif entry.get("type") in {"A", "AAAA", "CNAME"} and entry.get("value"):
            subs.add(entry["value"].lower().rstrip("."))
    for sub in data.get("subdomains", []) or []:
        subs.add(f"{sub}.{domain}")
    return {s for s in subs if s == domain or s.endswith("." + domain)}
