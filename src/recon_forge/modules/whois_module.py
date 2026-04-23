"""Phase 1 — Whois lookup for the root domain."""

from __future__ import annotations

import asyncio
from typing import Any

from recon_forge.core.context import ReconContext
from recon_forge.core.factory import register
from recon_forge.core.models import Phase
from recon_forge.core.module_base import BaseModule


def _whois_sync(domain: str) -> dict[str, Any]:
    import whois  # type: ignore[import-untyped]

    data = whois.whois(domain)
    # ``whois`` objects are dict-like but contain datetime objects we need to
    # make JSON-serialisable.
    out: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, list):
            out[key] = [str(v) for v in value]
        elif value is None:
            out[key] = None
        else:
            out[key] = str(value)
    return out


@register
class WhoisModule(BaseModule):
    name = "whois"
    phase = Phase.PASSIVE

    async def run(self, ctx: ReconContext) -> None:
        try:
            data = await asyncio.to_thread(_whois_sync, ctx.target.domain)
        except Exception as exc:
            self.log.warning("whois failed for %s: %s", ctx.target.domain, exc)
            return
        key = ctx.target.domain.lower().rstrip(".")
        host = ctx.hosts.get(key)
        if host is None:
            from recon_forge.core.models import Host

            host = Host(hostname=ctx.target.domain, sources={"whois"})
            await ctx.upsert_hosts([host])
            host = ctx.hosts[key]
        host.http["whois"] = data
        self.log.info("Whois for %s: registrar=%s", ctx.target.domain, data.get("registrar"))
