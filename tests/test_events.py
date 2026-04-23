"""EventBus tests."""

from __future__ import annotations

import pytest

from recon_forge.core.events import Event, EventBus, EventType, Observer


@pytest.mark.asyncio
async def test_subscribe_specific_event_type() -> None:
    bus = EventBus()
    received: list[Event] = []

    async def handler(event: Event) -> None:
        received.append(event)

    bus.subscribe(EventType.HOST_DISCOVERED, handler)
    await bus.emit(Event(type=EventType.HOST_DISCOVERED, payload={"hostname": "a.example.com"}))
    await bus.emit(Event(type=EventType.MODULE_STARTED, payload={"module": "dns"}))

    assert len(received) == 1
    assert received[0].payload["hostname"] == "a.example.com"


@pytest.mark.asyncio
async def test_wildcard_subscription_receives_everything() -> None:
    bus = EventBus()
    received: list[Event] = []

    async def handler(event: Event) -> None:
        received.append(event)

    bus.subscribe(None, handler)
    for et in (EventType.ENGINE_STARTED, EventType.MODULE_FINISHED):
        await bus.emit(Event(type=et))
    assert {e.type for e in received} == {EventType.ENGINE_STARTED, EventType.MODULE_FINISHED}


@pytest.mark.asyncio
async def test_observer_registration_respects_subscribes_to() -> None:
    class MyObserver(Observer):
        subscribes_to = (EventType.FINDING_CREATED,)

        def __init__(self) -> None:
            self.events: list[Event] = []

        async def handle(self, event: Event) -> None:
            self.events.append(event)

    bus = EventBus()
    obs = MyObserver()
    bus.register(obs)
    await bus.emit(Event(type=EventType.FINDING_CREATED, payload={"title": "x"}))
    await bus.emit(Event(type=EventType.MODULE_STARTED))
    assert len(obs.events) == 1


@pytest.mark.asyncio
async def test_handler_exception_does_not_stall_bus() -> None:
    bus = EventBus()
    good: list[Event] = []

    async def bad(_: Event) -> None:
        raise RuntimeError("boom")

    async def good_handler(event: Event) -> None:
        good.append(event)

    bus.subscribe(EventType.MODULE_STARTED, bad)
    bus.subscribe(EventType.MODULE_STARTED, good_handler)

    await bus.emit(Event(type=EventType.MODULE_STARTED))
    assert len(good) == 1


@pytest.mark.asyncio
async def test_sync_handler_is_supported() -> None:
    bus = EventBus()
    received: list[Event] = []

    def handler(event: Event) -> None:
        received.append(event)

    bus.subscribe(EventType.ENGINE_STARTED, handler)
    await bus.emit(Event(type=EventType.ENGINE_STARTED))
    assert len(received) == 1
