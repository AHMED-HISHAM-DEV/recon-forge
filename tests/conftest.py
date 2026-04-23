"""Shared test fixtures."""

from __future__ import annotations

import pytest

from recon_forge.config import Config
from recon_forge.core.context import ReconContext
from recon_forge.core.events import EventBus
from recon_forge.core.models import Target


@pytest.fixture
def config() -> Config:
    return Config()


@pytest.fixture
def ctx(config: Config) -> ReconContext:
    return ReconContext(
        target=Target(domain="example.com"),
        config=config,
        bus=EventBus(),
    )
