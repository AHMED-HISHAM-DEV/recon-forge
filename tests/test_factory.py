"""Tests for the ModuleFactory."""

from __future__ import annotations

import pytest

from recon_forge.core.context import ReconContext
from recon_forge.core.factory import ModuleFactory
from recon_forge.core.models import Phase
from recon_forge.core.module_base import BaseModule


class _Alpha(BaseModule):
    name = "alpha"
    phase = Phase.PASSIVE

    async def run(self, ctx: ReconContext) -> None:  # pragma: no cover
        return


class _Beta(BaseModule):
    name = "beta"
    phase = Phase.EXPANSION

    async def run(self, ctx: ReconContext) -> None:  # pragma: no cover
        return


def test_register_and_build() -> None:
    factory = ModuleFactory()
    factory.register_all([_Alpha, _Beta])
    assert factory.registered() == ["alpha", "beta"]
    instances = factory.build(["beta", "alpha"])
    assert [m.name for m in instances] == ["beta", "alpha"]


def test_register_duplicate_raises() -> None:
    factory = ModuleFactory()
    factory.register(_Alpha)
    with pytest.raises(ValueError, match="already registered"):
        factory.register(_Alpha)


def test_build_unknown_raises() -> None:
    factory = ModuleFactory()
    with pytest.raises(KeyError, match="Unknown module"):
        factory.build(["does-not-exist"])


def test_by_phase_filters_correctly() -> None:
    factory = ModuleFactory()
    factory.register_all([_Alpha, _Beta])
    passive = factory.by_phase(Phase.PASSIVE)
    assert passive == [_Alpha]


def test_register_missing_name_raises() -> None:
    class NoName(BaseModule):
        async def run(self, ctx: ReconContext) -> None:  # pragma: no cover
            return

    factory = ModuleFactory()
    with pytest.raises(ValueError, match="non-empty"):
        factory.register(NoName)
