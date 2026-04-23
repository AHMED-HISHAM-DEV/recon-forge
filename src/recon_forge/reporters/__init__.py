"""Output formatters for recon runs (JSON, Markdown)."""

from __future__ import annotations

from recon_forge.reporters.base import BaseReporter
from recon_forge.reporters.json_reporter import JsonReporter
from recon_forge.reporters.markdown_reporter import MarkdownReporter
from recon_forge.reporters.progress_observer import ProgressObserver

REPORTERS: dict[str, type[BaseReporter]] = {
    "json": JsonReporter,
    "markdown": MarkdownReporter,
}

__all__ = ["REPORTERS", "BaseReporter", "JsonReporter", "MarkdownReporter", "ProgressObserver"]
