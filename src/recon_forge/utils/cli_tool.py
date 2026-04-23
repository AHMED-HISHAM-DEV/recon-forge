"""Helpers for integrating optional external CLI tools (subfinder, httpx, etc.)."""

from __future__ import annotations

import asyncio
import logging
import shutil

log = logging.getLogger(__name__)


def which(tool: str) -> str | None:
    """Return absolute path if ``tool`` is on PATH, else None."""
    return shutil.which(tool)


async def run_cli(
    argv: list[str],
    *,
    stdin: str | None = None,
    timeout: float = 120.0,
) -> tuple[int, str, str]:
    """Run a CLI tool asynchronously and capture stdout/stderr."""
    log.debug("Executing CLI: %s", " ".join(argv))
    proc = await asyncio.create_subprocess_exec(
        *argv,
        stdin=asyncio.subprocess.PIPE if stdin else None,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(
            proc.communicate(stdin.encode() if stdin else None),
            timeout=timeout,
        )
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise
    return (
        proc.returncode or 0,
        stdout_b.decode(errors="replace"),
        stderr_b.decode(errors="replace"),
    )
