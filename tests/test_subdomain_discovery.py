"""Unit tests for subdomain_discovery helpers (no network)."""

from __future__ import annotations

import pytest

from recon_forge.modules.subdomain_discovery import SubdomainDiscoveryModule


@pytest.mark.asyncio
async def test_permutations_include_seed_and_word_product() -> None:
    mod = SubdomainDiscoveryModule()
    seeds = {"api.example.com", "blog.example.com"}
    perms = await mod._permutations("example.com", seeds, None)
    assert "dev.example.com" in perms
    assert any(p.startswith("api-") for p in perms)
    assert all(p.endswith("example.com") for p in perms)


@pytest.mark.asyncio
async def test_permutations_tolerates_empty_seeds() -> None:
    mod = SubdomainDiscoveryModule()
    perms = await mod._permutations("example.com", set(), None)
    # Still produces `<word>.example.com` candidates.
    assert "dev.example.com" in perms
    assert "staging.example.com" in perms
