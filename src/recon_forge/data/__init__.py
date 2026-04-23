"""Static data shipped with Recon Forge (small wordlists, fingerprints).

Large wordlists are deliberately NOT bundled — users should point the relevant
config knobs (``subdomains.wordlist``, ``subdomains.permutation_wordlist``) at
their own, e.g. `SecLists/Discovery/DNS/deepmagic.com-prefixes-top50000.txt`.
"""

from __future__ import annotations

from importlib.resources import files


def _load_lines(name: str) -> list[str]:
    text = (files(__package__) / name).read_text(encoding="utf-8")
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]


DEFAULT_SUBDOMAIN_WORDLIST: list[str] = _load_lines("subdomains_top.txt")
DEFAULT_PERMUTATION_WORDLIST: list[str] = _load_lines("permutations_top.txt")

__all__ = ["DEFAULT_PERMUTATION_WORDLIST", "DEFAULT_SUBDOMAIN_WORDLIST"]
