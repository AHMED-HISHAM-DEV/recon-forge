# Architecture

Recon Forge follows three deliberate design principles:

1. **Async-first.** Every I/O operation (HTTP, DNS, subprocess) is awaitable.
   CPU-bound work — which in recon is essentially only Whois parsing and HTML
   parsing — is deferred to a thread pool with `asyncio.to_thread`.
2. **Modules are the unit of extension, not classes within the engine.** The
   engine knows nothing about DNS or CT logs. It only knows how to run a
   `BaseModule` against a `ReconContext`.
3. **Events describe what happened, not what to do next.** Phase-gating gives
   modules a useful ordering guarantee, but cross-module coordination goes
   through the `EventBus` so reporters, UIs, or plug-ins can subscribe without
   coupling.

## Component diagram

```
┌──────────────────────── cli.py ────────────────────────┐
│ Typer app — parses args, builds Config + ReconContext. │
└────────────┬───────────────────────────────────────────┘
             │
             ▼
┌─────────── ReconEngine ──────────┐
│  run()                            │
│   for phase in Phase.ordered():   │
│     gather(module.run(ctx) …)     │
└────────────┬──────────────────────┘
             │ emits lifecycle events
             ▼
     ┌─────── EventBus ────────┐
     │  pub/sub, async-safe    │
     └─┬───────────────────────┘
       │
   ┌───▼───────┐   ┌────────────────┐
   │ Reporters │   │ ProgressObserver│ (rich-based live UI)
   └───────────┘   └────────────────┘
```

## Why not a single mega-module per phase?

Granular modules make it trivial to:

- Replace the built-in CT-log client with a different CT source without
  touching subdomain permutations.
- Add a future `PortScanModule` (Phase 3) that consumes the host set produced
  by `SubdomainDiscoveryModule` and publishes open ports back to the same
  `ReconContext`.
- Run a single module in isolation during development:
  `recon-forge run target.com -m subdomain_discovery`.

## Threading model

Recon Forge is strictly single-process, single-event-loop. The only threads we
create are transparent ones: `asyncio.to_thread(_whois_sync, …)` and the
resolver workers inside `dnspython`'s async resolver. This keeps the code
predictable and debuggable — a `py-spy dump` on the process always shows a
single interpretable stack per phase.

## Failure isolation

`ReconEngine._run_module` catches exceptions from each module, emits a
`MODULE_FAILED` event, and continues. One misbehaving integration cannot kill
the run. The `AsyncHttpClient` additionally retries transient HTTP statuses
(408, 425, 429, 5xx) with exponential backoff + jitter.

## Configuration precedence

```
CLI flag  >  YAML config  >  Environment variable  >  Built-in default
```

API keys are **always** read from environment variables — the config loader
never accepts them from YAML. This keeps committed configs safe.
