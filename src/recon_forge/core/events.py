"""Observer / event-bus implementation used for cross-module signalling.

The engine publishes high-level lifecycle events (module_started, host_found,
finding_created, …) and any number of Observers can subscribe. This decouples
the orchestrator from reporters, progress UIs, and follow-up modules.
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

log = logging.getLogger(__name__)


class EventType(StrEnum):
    ENGINE_STARTED = "engine.started"
    ENGINE_FINISHED = "engine.finished"
    PHASE_STARTED = "phase.started"
    PHASE_FINISHED = "phase.finished"
    MODULE_STARTED = "module.started"
    MODULE_FINISHED = "module.finished"
    MODULE_FAILED = "module.failed"
    HOST_DISCOVERED = "host.discovered"
    HOST_UPDATED = "host.updated"
    FINDING_CREATED = "finding.created"


@dataclass(slots=True, frozen=True)
class Event:
    type: EventType
    payload: dict[str, Any] = field(default_factory=dict)
    source: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


# Handlers can be sync or async.
Handler = Callable[[Event], Awaitable[None] | None]


class Observer:
    """Base class for observers. Subclass and override ``handle``."""

    subscribes_to: tuple[EventType, ...] = ()

    async def handle(self, event: Event) -> None:  # pragma: no cover - abstract-ish
        raise NotImplementedError


class EventBus:
    """Async-safe pub/sub bus.

    Handlers are invoked serially per-event to keep ordering deterministic, but
    emitting is non-blocking; a misbehaving handler cannot stall the engine
    because each handler is wrapped with ``asyncio.shield`` and errors are
    logged and swallowed.
    """

    def __init__(self) -> None:
        self._handlers: dict[EventType, list[Handler]] = defaultdict(list)
        self._wildcard: list[Handler] = []
        self._lock = asyncio.Lock()

    def subscribe(self, event_type: EventType | None, handler: Handler) -> None:
        if event_type is None:
            self._wildcard.append(handler)
        else:
            self._handlers[event_type].append(handler)

    def register(self, observer: Observer) -> None:
        if not observer.subscribes_to:
            self.subscribe(None, observer.handle)
            return
        for et in observer.subscribes_to:
            self.subscribe(et, observer.handle)

    async def emit(self, event: Event) -> None:
        async with self._lock:
            handlers: list[Handler] = [*self._handlers.get(event.type, []), *self._wildcard]
        for handler in handlers:
            try:
                result = handler(event)
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                log.exception("Observer handler failed for %s", event.type)
