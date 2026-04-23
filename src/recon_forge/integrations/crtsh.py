"""crt.sh certificate transparency log client."""

from __future__ import annotations

import json
import logging

from recon_forge.utils.http import AsyncHttpClient

log = logging.getLogger(__name__)


async def query_crtsh(domain: str, client: AsyncHttpClient) -> set[str]:
    """Query crt.sh for subdomains via its JSON endpoint.

    The endpoint occasionally returns non-JSON or times out; we swallow errors
    and return an empty set so callers can keep going with other sources.
    """
    url = "https://crt.sh/"
    try:
        resp = await client.get(url, params={"q": f"%.{domain}", "output": "json"})
    except Exception as exc:
        log.warning("crt.sh query failed for %s: %s", domain, exc)
        return set()
    if resp.status != 200 or not resp.body:
        log.debug("crt.sh returned HTTP %s for %s", resp.status, domain)
        return set()
    try:
        entries = json.loads(resp.text())
    except json.JSONDecodeError:
        log.warning("crt.sh returned non-JSON payload for %s", domain)
        return set()

    found: set[str] = set()
    for entry in entries:
        name_value = entry.get("name_value") or ""
        common_name = entry.get("common_name") or ""
        for raw in (*name_value.splitlines(), common_name):
            host = raw.strip().lower().lstrip("*.").rstrip(".")
            if not host or "*" in host:
                continue
            if host == domain or host.endswith("." + domain):
                found.add(host)
    return found
