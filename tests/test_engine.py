"""Engine integration tests (no network)."""

from __future__ import annotations

import pytest

from recon_forge.core.context import ReconContext
from recon_forge.core.engine import ReconEngine
from recon_forge.core.events import Event, EventBus, EventType
from recon_forge.core.factory import ModuleFactory
from recon_forge.core.models import Finding, Host, Phase, Severity, Target
from recon_forge.core.module_base import BaseModule


class _PassiveMod(BaseModule):
    name = "passive_test"
    phase = Phase.PASSIVE

    async def run(self, ctx: ReconContext) -> None:
        await ctx.upsert_hosts([Host(hostname="root.example.com", sources={self.name})])


class _ExpansionMod(BaseModule):
    name = "expansion_test"
    phase = Phase.EXPANSION

    async def run(self, ctx: ReconContext) -> None:
        # Expansion must see the passive host (phases run sequentially).
        assert "root.example.com" in ctx.hosts
        await ctx.upsert_hosts([Host(hostname="api.example.com", sources={self.name})])


class _FingerprintMod(BaseModule):
    name = "fingerprint_test"
    phase = Phase.FINGERPRINTING

    async def run(self, ctx: ReconContext) -> None:
        await ctx.add_finding(
            Finding(title="Test finding", description="…", severity=Severity.INFO, module=self.name)
        )


class _FailingMod(BaseModule):
    name = "failing_test"
    phase = Phase.PASSIVE

    async def run(self, ctx: ReconContext) -> None:
        raise RuntimeError("boom")


@pytest.mark.asyncio
async def test_engine_runs_phases_in_order_and_passes_state() -> None:
    factory = ModuleFactory()
    factory.register_all([_PassiveMod, _ExpansionMod, _FingerprintMod])

    from recon_forge.config import Config

    ctx = ReconContext(target=Target(domain="example.com"), config=Config(), bus=EventBus())
    engine = ReconEngine(ctx, factory=factory)
    await engine.run()

    assert set(ctx.hosts) == {"root.example.com", "api.example.com"}
    assert len(ctx.findings) == 1


@pytest.mark.asyncio
async def test_engine_contains_module_failures() -> None:
    factory = ModuleFactory()
    factory.register_all([_FailingMod, _PassiveMod])

    events: list[Event] = []
    bus = EventBus()
    bus.subscribe(None, lambda e: events.append(e))

    from recon_forge.config import Config

    ctx = ReconContext(target=Target(domain="example.com"), config=Config(), bus=bus)
    engine = ReconEngine(ctx, factory=factory)
    await engine.run()  # must not raise

    failed = [e for e in events if e.type == EventType.MODULE_FAILED]
    assert len(failed) == 1
    assert failed[0].payload["module"] == "failing_test"
    # Sibling module still ran.
    assert "root.example.com" in ctx.hosts
