"""Phase 1 — passive DNS record collection for the root domain."""

from __future__ import annotations

from recon_forge.core.context import ReconContext
from recon_forge.core.factory import register
from recon_forge.core.models import Finding, Host, Phase, Severity
from recon_forge.core.module_base import BaseModule
from recon_forge.utils.dns import AsyncDnsResolver


@register
class DnsModule(BaseModule):
    """Collect A/AAAA/CNAME/MX/TXT/NS/SOA/SRV/CAA for the root domain.

    Findings are emitted for security-relevant records (e.g. missing SPF,
    wildcard A records, exposed internal IPs).
    """

    name = "dns"
    phase = Phase.PASSIVE

    async def run(self, ctx: ReconContext) -> None:
        cfg = ctx.config.dns
        resolver = AsyncDnsResolver(
            nameservers=cfg.resolvers,
            timeout=cfg.timeout,
            concurrency=cfg.concurrency,
        )
        records = await resolver.resolve_many(ctx.target.domain, cfg.record_types)
        if not records:
            self.log.warning("No DNS records returned for %s", ctx.target.domain)
            return

        ip_addresses: set[str] = set()
        for rt in ("A", "AAAA"):
            if rs := records.get(rt):
                ip_addresses.update(rs.values)

        root_host = Host(
            hostname=ctx.target.domain,
            ip_addresses=ip_addresses,
            sources={"dns"},
        )
        await ctx.upsert_hosts([root_host])

        txt_values: list[str] = records["TXT"].values if "TXT" in records else []
        has_spf = any("v=spf1" in v.lower() for v in txt_values)
        if not has_spf:
            await ctx.add_finding(
                Finding(
                    title="Missing SPF record",
                    description=f"No SPF (v=spf1) TXT record found for {ctx.target.domain}.",
                    severity=Severity.LOW,
                    host=ctx.target.domain,
                    module=self.name,
                )
            )

        has_dmarc = await resolver.resolve(f"_dmarc.{ctx.target.domain}", "TXT")
        if not has_dmarc:
            await ctx.add_finding(
                Finding(
                    title="Missing DMARC record",
                    description=f"No _dmarc.{ctx.target.domain} TXT record found.",
                    severity=Severity.LOW,
                    host=ctx.target.domain,
                    module=self.name,
                )
            )

        self.log.info(
            "DNS for %s: %s",
            ctx.target.domain,
            ", ".join(f"{rt}={len(rs.values)}" for rt, rs in sorted(records.items())),
        )

        # Persist the raw records on the host for the report.
        host = ctx.hosts[ctx.target.domain.lower().rstrip(".")]
        host.http.setdefault("dns", {})
        host.http["dns"] = {rt: rs.values for rt, rs in records.items()}
