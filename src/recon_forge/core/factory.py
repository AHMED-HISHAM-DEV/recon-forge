"""Factory + registry that turns config entries into ``BaseModule`` instances.

This is a classic Factory pattern: modules register themselves (by decorator or
explicit ``register`` call) and the engine asks the factory for a list of
configured module instances. New modules (e.g. a future ``PortScanModule``)
plug in without touching the engine.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

from recon_forge.core.models import Phase
from recon_forge.core.module_base import BaseModule

ModuleBuilder = Callable[..., BaseModule]


class ModuleFactory:
    """Registry for module classes keyed by ``name``."""

    def __init__(self) -> None:
        self._registry: dict[str, type[BaseModule]] = {}

    def register[T: BaseModule](self, module_cls: type[T]) -> type[T]:
        name = getattr(module_cls, "name", None)
        if not name or name == "base":
            raise ValueError(f"Module {module_cls!r} must define a non-empty `name` attribute")
        if name in self._registry:
            raise ValueError(f"Module '{name}' is already registered")
        self._registry[name] = module_cls
        return module_cls

    def register_all(self, modules: Iterable[type[BaseModule]]) -> None:
        for m in modules:
            self.register(m)

    def registered(self) -> list[str]:
        return sorted(self._registry)

    def build(self, names: Iterable[str]) -> list[BaseModule]:
        instances: list[BaseModule] = []
        for name in names:
            cls = self._registry.get(name)
            if cls is None:
                raise KeyError(f"Unknown module '{name}'. Known: {self.registered()}")
            instances.append(cls())
        return instances

    def build_all(self) -> list[BaseModule]:
        return [cls() for cls in self._registry.values()]

    def by_phase(self, phase: Phase) -> list[type[BaseModule]]:
        return [cls for cls in self._registry.values() if cls.phase == phase]


#: Global default factory used by the built-in modules. Custom deployments may
#: construct their own :class:`ModuleFactory` instead.
default_factory = ModuleFactory()


def register[T: BaseModule](module_cls: type[T]) -> type[T]:
    """Decorator shortcut for registering into the default factory."""
    return default_factory.register(module_cls)
