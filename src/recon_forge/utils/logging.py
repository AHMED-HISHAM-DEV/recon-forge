"""Central logging setup using ``rich`` for pretty console output."""

from __future__ import annotations

import logging

from rich.console import Console
from rich.logging import RichHandler

_console: Console | None = None


def get_console() -> Console:
    global _console
    if _console is None:
        _console = Console(stderr=False)
    return _console


def configure_logging(verbosity: int = 0, *, json_logs: bool = False) -> None:
    """Configure root logger.

    ``verbosity``: 0 = WARNING, 1 = INFO, 2+ = DEBUG.
    """
    level = logging.WARNING
    if verbosity == 1:
        level = logging.INFO
    elif verbosity >= 2:
        level = logging.DEBUG

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level)

    if json_logs:
        handler: logging.Handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter(
                '{"time":"%(asctime)s","level":"%(levelname)s",'
                '"logger":"%(name)s","msg":%(message)r}'
            )
        )
    else:
        handler = RichHandler(
            console=get_console(),
            show_time=True,
            show_level=True,
            show_path=False,
            markup=False,
            rich_tracebacks=True,
        )
    root.addHandler(handler)

    # Quiet chatty 3rd-party loggers unless we're in DEBUG mode.
    if level > logging.DEBUG:
        for noisy in ("asyncio", "aiohttp.access", "aiohttp.client", "urllib3"):
            logging.getLogger(noisy).setLevel(logging.WARNING)
