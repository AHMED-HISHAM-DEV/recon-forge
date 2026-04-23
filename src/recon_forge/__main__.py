"""Allow ``python -m recon_forge`` to launch the CLI."""

from __future__ import annotations

from recon_forge.cli import app


def main() -> None:
    app()


if __name__ == "__main__":
    main()
