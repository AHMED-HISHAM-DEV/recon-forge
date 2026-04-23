"""Typer-based CLI entrypoint.

``python -m recon_forge`` and ``recon-forge`` both resolve here.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated

import typer

# Ensure built-in modules are registered with the default factory.
import recon_forge.modules  # noqa: F401
from recon_forge.config import Config
from recon_forge.core.context import ReconContext
from recon_forge.core.engine import ReconEngine
from recon_forge.core.events import EventBus
from recon_forge.core.models import Target
from recon_forge.reporters import REPORTERS, ProgressObserver
from recon_forge.utils.logging import configure_logging

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Recon Forge — Next-Gen Automated Reconnaissance Framework.",
)


@app.command()
def run(
    domain: Annotated[str, typer.Argument(help="Root domain to enumerate.")],
    config_path: Annotated[
        Path | None, typer.Option("--config", "-c", help="Path to YAML config file.")
    ] = None,
    output_dir: Annotated[
        Path, typer.Option("--output", "-o", help="Directory for generated reports.")
    ] = Path("reports"),
    modules: Annotated[
        list[str] | None,
        typer.Option("--module", "-m", help="Run only the named modules (repeatable)."),
    ] = None,
    scope: Annotated[
        list[str] | None,
        typer.Option("--scope", help="Additional in-scope root domains (repeatable)."),
    ] = None,
    formats: Annotated[
        list[str] | None,
        typer.Option("--format", "-f", help="Output format(s): json, markdown."),
    ] = None,
    verbose: Annotated[int, typer.Option("--verbose", "-v", count=True)] = 1,
) -> None:
    """Run a full recon pipeline against DOMAIN."""
    configure_logging(verbose)
    cfg = Config.load(config_path)
    cfg.output.directory = output_dir
    if formats is None:
        formats = ["json", "markdown"]
    cfg.output.formats = formats
    if scope:
        cfg.scope.extend(scope)
    if modules:
        cfg.modules = modules

    target = Target(domain=domain.lower().strip("."), scope=list(cfg.scope))
    bus = EventBus()
    bus.register(ProgressObserver())

    ctx = ReconContext(target=target, config=cfg, bus=bus)
    engine = ReconEngine(ctx, module_names=cfg.modules)

    asyncio.run(engine.run())

    for fmt in formats:
        reporter_cls = REPORTERS.get(fmt)
        if reporter_cls is None:
            typer.echo(f"Unknown format: {fmt}", err=True)
            continue
        path = reporter_cls().write(ctx, cfg.output.directory)
        typer.echo(f"[{fmt}] report written to {path}")


@app.command("list-modules")
def list_modules() -> None:
    """List every module registered with the default factory."""
    from recon_forge.core.factory import default_factory

    for name in default_factory.registered():
        cls = default_factory._registry[name]
        typer.echo(f"{name:<22} phase={cls.phase.value}")


if __name__ == "__main__":
    app()
