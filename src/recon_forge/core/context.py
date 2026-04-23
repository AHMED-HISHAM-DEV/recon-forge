"""Shared run context passed between engine and modules."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from recon_forge.core.events import Event, EventBus, EventType
from recon_forge.core.models import Finding, Host, Target

if TYPE_CHECKING:
    from recon_forge.config import Config


@dataclass
class ReconContext:
    """Mutable state passed to every module during a run."""

    target: Target
    config: Config
    bus: EventBus
    hosts: dict[str, Host] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def upsert_hosts(self, hosts: Iterable[Host]) -> list[Host]:
        """Merge or insert hosts and emit events. Returns newly-inserted hosts."""
        new_hosts: list[Host] = []
        async with self._lock:
            for host in hosts:
                key = host.hostname.lower().rstrip(".")
                existing = self.hosts.get(key)
                if existing is None:
                    self.hosts[key] = host
                    new_hosts.append(host)
                else:
                    existing.merge(host)
        for host in new_hosts:
            await self.bus.emit(
                Event(
                    type=EventType.HOST_DISCOVERED,
                    payload={"hostname": host.hostname, "sources": sorted(host.sources)},
                )
            )
        return new_hosts

    async def add_finding(self, finding: Finding) -> None:
        async with self._lock:
            self.findings.append(finding)
        await self.bus.emit(
            Event(
                type=EventType.FINDING_CREATED,
                payload={
                    "title": finding.title,
                    "severity": finding.severity.value,
                    "host": finding.host,
                    "module": finding.module,
                },
                source=finding.module,
            )
        )

    def live_hosts(self) -> list[Host]:
        return [h for h in self.hosts.values() if h.alive]
