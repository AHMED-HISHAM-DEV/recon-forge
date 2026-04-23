"""Machine-readable JSON report."""

from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from recon_forge.core.context import ReconContext
from recon_forge.reporters.base import BaseReporter


def _default(obj: Any) -> Any:
    if isinstance(obj, set):
        return sorted(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    if is_dataclass(obj):
        return asdict(obj)
    if isinstance(obj, Path):
        return str(obj)
    if hasattr(obj, "value"):  # Enum
        return obj.value
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


class JsonReporter(BaseReporter):
    extension = "json"

    def write(self, ctx: ReconContext, directory: Path) -> Path:
        path = self._output_path(ctx, directory, self.extension)
        payload = {
            "target": asdict(ctx.target),
            "generated_at": datetime.now(UTC).isoformat(),
            "hosts": [asdict(h) for h in ctx.hosts.values()],
            "findings": [asdict(f) for f in ctx.findings],
            "summary": {
                "total_hosts": len(ctx.hosts),
                "live_hosts": sum(1 for h in ctx.hosts.values() if h.alive),
                "findings": len(ctx.findings),
            },
        }
        path.write_text(json.dumps(payload, default=_default, indent=2, sort_keys=True))
        return path
