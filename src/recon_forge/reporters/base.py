"""Reporter contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from recon_forge.core.context import ReconContext


class BaseReporter(ABC):
    """Persist the final :class:`ReconContext` to disk in a specific format."""

    extension: str = ""

    @abstractmethod
    def write(self, ctx: ReconContext, directory: Path) -> Path:
        """Persist the report and return the path to the generated file."""

    @staticmethod
    def _output_path(ctx: ReconContext, directory: Path, extension: str) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        safe_domain = ctx.target.domain.replace(":", "_").replace("/", "_")
        return directory / f"recon-{safe_domain}.{extension}"
