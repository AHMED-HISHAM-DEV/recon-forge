"""Abstract base class every recon module inherits from."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from recon_forge.core.context import ReconContext
from recon_forge.core.models import Phase


class BaseModule(ABC):
    """Contract for a recon module.

    Subclasses declare ``name`` and ``phase`` and implement :meth:`run`. The
    engine handles timing, logging, error capture, and event emission.
    """

    #: Human-readable identifier. MUST be unique across all modules.
    name: str = "base"
    #: Which phase this module belongs to.
    phase: Phase = Phase.PASSIVE
    #: Modules in the same phase are run concurrently; cross-phase ordering
    #: follows :meth:`Phase.ordered`.
    requires: tuple[str, ...] = ()
    #: When False the engine skips this module entirely.
    enabled: bool = True

    def __init__(self) -> None:
        self.log = logging.getLogger(f"recon_forge.modules.{self.name}")

    @abstractmethod
    async def run(self, ctx: ReconContext) -> None:
        """Execute the module against the shared ``ReconContext``."""

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name} phase={self.phase.value}>"
