"""Top-level launcher.

The real CLI lives in :mod:`recon_forge.cli`. Keeping a thin ``main.py`` at the
repo root makes the tool runnable with ``python main.py example.com`` without
an install step, matching the layout developers expect from a stand-alone
security tool.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Support running directly from a source checkout without `pip install`.
_SRC = Path(__file__).parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from recon_forge.cli import app  # noqa: E402


def main() -> None:
    app()


if __name__ == "__main__":
    main()
