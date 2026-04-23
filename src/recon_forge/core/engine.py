"""The async orchestrator that runs recon phases in order."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterable

from recon_forge.core.context import ReconContext
from recon_forge.core.events import Event, EventBus, EventType
from recon_forge.core.factory import ModuleFactory, default_factory
from recon_forge.core.models import Phase
from recon_forge.core.module_base import BaseModule

log = logging.getLogger(__name__)


class ReconEngine:
    """Coordinates phase-by-phase execution of modules.

    - Modules in the same phase run concurrently.
    - Between phases the engine awaits completion so downstream modules see
      full upstream state (e.g. Validation sees every subdomain discovered).
    - Module failures are contained: one module crashing never cancels its
      siblings.
    """

    def __init__(
        self,
        ctx: ReconContext,
        factory: ModuleFactory | None = None,
        module_names: Iterable[str] | None = None,
    ) -> None:
        self.ctx = ctx
        self.factory = factory or default_factory
        if module_names is None:
            self.modules: list[BaseModule] = self.factory.build_all()
        else:
            self.modules = self.factory.build(module_names)
        self.modules = [m for m in self.modules if m.enabled]

    @property
    def bus(self) -> EventBus:
        return self.ctx.bus

    async def run(self) -> ReconContext:
        started = time.perf_counter()
        await self.bus.emit(
            Event(
                type=EventType.ENGINE_STARTED,
                payload={
                    "target": self.ctx.target.domain,
                    "modules": [m.name for m in self.modules],
                },
            )
        )
        try:
            for phase in Phase.ordered():
                phase_mods = [m for m in self.modules if m.phase == phase]
                if not phase_mods:
                    continue
                await self._run_phase(phase, phase_mods)
        finally:
            elapsed = time.perf_counter() - started
            await self.bus.emit(
                Event(
                    type=EventType.ENGINE_FINISHED,
                    payload={
                        "elapsed": round(elapsed, 3),
                        "hosts": len(self.ctx.hosts),
                        "findings": len(self.ctx.findings),
                    },
                )
            )
        return self.ctx

    async def _run_phase(self, phase: Phase, modules: list[BaseModule]) -> None:
        log.info("Phase %s starting (%d modules)", phase.value, len(modules))
        await self.bus.emit(
            Event(
                type=EventType.PHASE_STARTED,
                payload={"phase": phase.value, "modules": [m.name for m in modules]},
            )
        )
        await asyncio.gather(*(self._run_module(m) for m in modules))
        await self.bus.emit(Event(type=EventType.PHASE_FINISHED, payload={"phase": phase.value}))

    async def _run_module(self, module: BaseModule) -> None:
        started = time.perf_counter()
        await self.bus.emit(
            Event(
                type=EventType.MODULE_STARTED,
                payload={"module": module.name, "phase": module.phase.value},
                source=module.name,
            )
        )
        try:
            await module.run(self.ctx)
        except Exception as exc:
            log.exception("Module %s failed", module.name)
            await self.bus.emit(
                Event(
                    type=EventType.MODULE_FAILED,
                    payload={"module": module.name, "error": str(exc)},
                    source=module.name,
                )
            )
            return
        elapsed = time.perf_counter() - started
        await self.bus.emit(
            Event(
                type=EventType.MODULE_FINISHED,
                payload={"module": module.name, "elapsed": round(elapsed, 3)},
                source=module.name,
            )
        )
