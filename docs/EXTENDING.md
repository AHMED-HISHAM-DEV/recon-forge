# Extending Recon Forge

This guide walks through adding a new module. The running example is a
**Port Scanning module** that slots into Phase 3 (Validation) alongside the
existing HTTP prober.

## 1. Pick your phase

`Phase` values are defined in `recon_forge/core/models.py`. Port scanning runs
after subdomain discovery (Phase 2) and before fingerprinting (Phase 4), so it
belongs in `Phase.VALIDATION`. Modules in the same phase run concurrently.

## 2. Subclass `BaseModule`

```python
# src/recon_forge/modules/port_scan_module.py
from __future__ import annotations

import asyncio

from recon_forge.core.context import ReconContext
from recon_forge.core.factory import register
from recon_forge.core.models import Finding, Phase, Severity
from recon_forge.core.module_base import BaseModule


@register
class PortScanModule(BaseModule):
    name = "port_scan"
    phase = Phase.VALIDATION

    #: Common sensitive ports to probe when no config override is provided.
    DEFAULT_PORTS: tuple[int, ...] = (
        21, 22, 23, 25, 53, 80, 110, 143, 443, 445, 465, 587, 993, 995,
        1433, 1521, 2375, 3306, 3389, 5432, 5672, 5900, 6379, 8080, 8443,
        9200, 11211, 27017,
    )

    async def run(self, ctx: ReconContext) -> None:
        hosts = list(ctx.hosts.values())
        ports = getattr(ctx.config, "port_scan_ports", self.DEFAULT_PORTS)
        semaphore = asyncio.Semaphore(500)

        async def probe(host_name: str, port: int) -> tuple[str, int] | None:
            async with semaphore:
                try:
                    _reader, writer = await asyncio.wait_for(
                        asyncio.open_connection(host_name, port),
                        timeout=3.0,
                    )
                except (OSError, asyncio.TimeoutError):
                    return None
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    pass
                return host_name, port

        tasks = [
            asyncio.create_task(probe(h.hostname, port))
            for h in hosts
            for port in ports
        ]
        for result in await asyncio.gather(*tasks):
            if result is None:
                continue
            host_name, port = result
            host = ctx.hosts[host_name.lower().rstrip(".")]
            host.ports.add(port)
            if port in {3389, 5900, 6379, 9200, 27017}:  # sensitive services
                await ctx.add_finding(
                    Finding(
                        title=f"Exposed service on port {port}",
                        description=f"{host_name}:{port} accepted a TCP connection.",
                        severity=Severity.HIGH,
                        host=host_name,
                        module=self.name,
                    )
                )
```

The `@register` decorator registers the class with the default
`ModuleFactory`, so it becomes automatically available to the engine.

## 3. Register the import

Built-in modules are pulled in by
[`src/recon_forge/modules/__init__.py`](../src/recon_forge/modules/__init__.py).
Add your new module there so importing `recon_forge.modules` registers it:

```python
# src/recon_forge/modules/__init__.py
from recon_forge.modules.port_scan_module import PortScanModule  # noqa: F401
```

## 4. Expose configuration (optional)

If your module needs tunables (port list, concurrency, timeouts), add a
dataclass to `recon_forge/config.py`:

```python
@dataclass(slots=True)
class PortScanConfig:
    ports: list[int] = field(default_factory=lambda: list(PortScanModule.DEFAULT_PORTS))
    concurrency: int = 500
    timeout: float = 3.0


@dataclass(slots=True)
class Config:
    # …existing fields…
    port_scan: PortScanConfig = field(default_factory=PortScanConfig)
```

Then extend `Config._from_dict` to parse the new key from YAML. The loader
only touches environment variables for API keys — everything else is
explicit.

## 5. Write tests

Drop a file in `tests/test_port_scan.py`. Use a small stub asyncio server so
the tests are hermetic:

```python
import asyncio
import pytest

from recon_forge.config import Config
from recon_forge.core.context import ReconContext
from recon_forge.core.events import EventBus
from recon_forge.core.models import Host, Target
from recon_forge.modules.port_scan_module import PortScanModule


@pytest.mark.asyncio
async def test_port_scan_detects_listening_port(unused_tcp_port: int) -> None:
    async def handler(reader, writer):
        writer.close()
        await writer.wait_closed()

    server = await asyncio.start_server(handler, "127.0.0.1", unused_tcp_port)
    async with server:
        ctx = ReconContext(target=Target(domain="example.com"), config=Config(), bus=EventBus())
        ctx.hosts["127.0.0.1"] = Host(hostname="127.0.0.1")

        mod = PortScanModule()
        mod.DEFAULT_PORTS = (unused_tcp_port,)  # type: ignore[misc]
        await mod.run(ctx)

    assert unused_tcp_port in ctx.hosts["127.0.0.1"].ports
```

## 6. Observe events (optional)

To react to the scan in real time — e.g., feed discovered open ports into a
Nuclei wrapper — subscribe to `EventType.HOST_UPDATED` or add a new event type
and publish it from `PortScanModule.run`.

## Checklist

- [ ] Subclass `BaseModule`, set `name` + `phase`.
- [ ] Decorate with `@register` **or** register manually with a
      custom `ModuleFactory` instance.
- [ ] Import the module from `recon_forge/modules/__init__.py` so it is
      loaded.
- [ ] Add configuration to `Config` if the module is tunable.
- [ ] Write tests under `tests/`.
- [ ] Document the module in `README.md`.
