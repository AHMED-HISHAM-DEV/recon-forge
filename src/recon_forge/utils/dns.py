"""Thin async DNS resolver built on dnspython + aiodns."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

import dns.asyncresolver
import dns.exception
import dns.rdatatype
import dns.resolver

log = logging.getLogger(__name__)


@dataclass(slots=True)
class DnsRecordSet:
    name: str
    record_type: str
    values: list[str]


class AsyncDnsResolver:
    """Wraps ``dns.asyncresolver.Resolver`` with concurrency + timeout knobs."""

    def __init__(
        self,
        nameservers: list[str] | None = None,
        timeout: float = 5.0,
        concurrency: int = 100,
    ) -> None:
        self.resolver = dns.asyncresolver.Resolver(configure=not nameservers)
        if nameservers:
            self.resolver.nameservers = nameservers
        self.resolver.lifetime = timeout
        self.resolver.timeout = timeout
        self._semaphore = asyncio.Semaphore(concurrency)

    async def resolve(self, name: str, record_type: str) -> DnsRecordSet | None:
        async with self._semaphore:
            try:
                answer = await self.resolver.resolve(name, record_type)
            except (
                dns.resolver.NoAnswer,
                dns.resolver.NXDOMAIN,
                dns.resolver.NoNameservers,
                dns.exception.Timeout,
            ):
                return None
            except Exception:
                log.debug("DNS resolve failed for %s %s", name, record_type, exc_info=True)
                return None
        values = [rdata.to_text() for rdata in answer]
        return DnsRecordSet(name=name, record_type=record_type, values=values)

    async def resolve_many(self, name: str, record_types: list[str]) -> dict[str, DnsRecordSet]:
        results = await asyncio.gather(*(self.resolve(name, rt) for rt in record_types))
        return {rs.record_type: rs for rs in results if rs is not None}

    async def resolve_a_aaaa(self, name: str) -> set[str]:
        out: set[str] = set()
        for rt in ("A", "AAAA"):
            rs = await self.resolve(name, rt)
            if rs:
                out.update(rs.values)
        return out
