"""An Observer that prints live progress using rich."""

from __future__ import annotations

import logging

from recon_forge.core.events import Event, EventType, Observer
from recon_forge.utils.logging import get_console

log = logging.getLogger(__name__)


class ProgressObserver(Observer):
    """Subscribe to all engine events and pretty-print key ones."""

    subscribes_to = ()

    def __init__(self) -> None:
        self.console = get_console()

    async def handle(self, event: Event) -> None:
        if event.type == EventType.ENGINE_STARTED:
            self.console.rule(f"[bold green]Recon run started: {event.payload.get('target')}[/]")
            self.console.print(
                f"Modules scheduled: {', '.join(event.payload.get('modules', []))}",
                highlight=False,
            )
        elif event.type == EventType.PHASE_STARTED:
            self.console.rule(f"[bold cyan]Phase: {event.payload.get('phase')}[/]")
        elif event.type == EventType.MODULE_STARTED:
            self.console.print(
                f"  ▶ [yellow]{event.payload.get('module')}[/] starting", highlight=False
            )
        elif event.type == EventType.MODULE_FINISHED:
            self.console.print(
                f"  ✓ [green]{event.payload.get('module')}[/] done in "
                f"{event.payload.get('elapsed')}s",
                highlight=False,
            )
        elif event.type == EventType.MODULE_FAILED:
            self.console.print(
                f"  ✗ [red]{event.payload.get('module')}[/] failed: {event.payload.get('error')}",
                highlight=False,
            )
        elif event.type == EventType.HOST_DISCOVERED:
            self.console.print(
                f"    + host [cyan]{event.payload.get('hostname')}[/]",
                highlight=False,
            )
        elif event.type == EventType.FINDING_CREATED:
            self.console.print(
                f"    ! finding [magenta]{event.payload.get('title')}[/] "
                f"({event.payload.get('severity')})",
                highlight=False,
            )
        elif event.type == EventType.ENGINE_FINISHED:
            self.console.rule(
                f"[bold green]Done in {event.payload.get('elapsed')}s — "
                f"{event.payload.get('hosts')} hosts, {event.payload.get('findings')} findings[/]"
            )
