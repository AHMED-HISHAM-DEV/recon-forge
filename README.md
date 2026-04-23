# Recon Forge

> **Next-Gen Automated Reconnaissance Framework** for Bug Bounty hunters and offensive security engineers.
> Built from scratch in Python 3.12 with `asyncio` / `aiohttp` for extreme concurrency.

Recon Forge runs a fully asynchronous 5-phase recon pipeline against a root
domain, aggregating passive intelligence from Certificate Transparency logs,
passive DNS APIs, and optional external tools (Subfinder, HTTPX), then
validating, fingerprinting, and crawling live hosts — culminating in
publication-quality JSON and Markdown reports.

```
┌─────────┐   ┌──────────────┐   ┌────────────┐   ┌────────────────┐   ┌─────────┐
│ PASSIVE │──▶│  EXPANSION   │──▶│ VALIDATION │──▶│ FINGERPRINTING │──▶│ CRAWLER │
│ DNS/Whois   │ CT, OSINT,  │   │ live hosts │   │ tech / CMS /   │   │ JS +    │
│         │   │ permutations │   │ + probes   │   │ headers        │   │ params  │
└─────────┘   └──────────────┘   └────────────┘   └────────────────┘   └─────────┘
```

## Why Recon Forge

- **Production-ready architecture** — class-based, fully typed modules, a
  proper Observer-based event bus, and a Factory-driven module registry so new
  phases slot in without touching the engine.
- **Extreme concurrency** — every phase is `asyncio`-native with configurable
  HTTP/DNS concurrency, retry with exponential backoff + jitter, and graceful
  failure isolation.
- **CLI-tool integration _and_ fallback** — uses [Subfinder]/[HTTPX] when
  installed but ships built-in `aiohttp`-based fallbacks and OSINT API
  integrations (crt.sh, AlienVault OTX, HackerTarget, Wayback, Shodan,
  BinaryEdge).
- **Bug-bounty-ready reports** — JSON + Markdown reporters with an Executive
  Summary, findings table, and per-host technology/endpoint detail.
- **Safe by default** — API keys come from environment variables only; configs
  are safe to commit.

## Installation

```bash
git clone https://github.com/AHMED-HISHAM-DEV/recon-forge.git
cd recon-forge
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

### Optional external tools

Recon Forge detects these automatically if they are on `PATH`:

- [`subfinder`](https://github.com/projectdiscovery/subfinder) — passive subdomain aggregator
- [`httpx`](https://github.com/projectdiscovery/httpx) — fast HTTP prober (ProjectDiscovery's Go binary, not the Python package)
- [`amass`](https://github.com/owasp-amass/amass) — OWASP Amass

## Quick start

```bash
# Run the full Phase 1-5 pipeline against a target.
python main.py run example.com

# Same via the installed entrypoint.
recon-forge run example.com --format json --format markdown -o ./reports

# Run a single phase/module.
recon-forge run example.com -m subdomain_discovery

# Load configuration and API keys.
export SHODAN_API_KEY=...
export BINARYEDGE_API_KEY=...
recon-forge run example.com -c config.example.yaml
```

List every registered module:

```bash
recon-forge list-modules
```

## Configuration

See [`config.example.yaml`](config.example.yaml). Precedence is
`CLI flag > YAML > env var > built-in default`. **Secrets are read from the
environment only** — see the env-var table in the example file.

## Architecture

```
src/recon_forge/
├── core/
│   ├── engine.py       # Async orchestrator
│   ├── events.py       # Observer / EventBus
│   ├── factory.py      # ModuleFactory registry
│   ├── module_base.py  # BaseModule ABC
│   ├── context.py      # Shared mutable run state
│   └── models.py       # Target / Host / Finding
├── modules/            # One module per phase
├── integrations/       # OSINT API clients (crt.sh, Shodan, …)
├── reporters/          # JSON + Markdown output + live progress observer
└── utils/              # Async HTTP client, DNS resolver, CLI-tool helper
```

- **Factory pattern** — each module registers itself (by decorator) with
  `default_factory`; the engine asks the factory for modules by name or
  enumerates all registered modules.
- **Observer pattern** — the engine publishes lifecycle events
  (`module_started`, `host_discovered`, `finding_created`, …). Any subscriber
  (progress UI, file logger, external webhook) can hook in without modifying
  the engine.
- **Phase gating** — modules inside a phase run concurrently; phases themselves
  run sequentially so downstream modules see the complete upstream state.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and
[`docs/EXTENDING.md`](docs/EXTENDING.md) for deeper dives and a walkthrough of
adding a new `PortScanModule`.

## Output

The JSON reporter emits a machine-readable dump suitable for pipeline
ingestion; the Markdown reporter produces a human-readable report you can drop
into a Bug Bounty platform (HackerOne, Bugcrowd, Intigriti).

## Development

```bash
ruff check src tests
ruff format --check src tests
pytest
```

CI runs lint + the test suite on Python 3.12 on every push and PR.

## Legal / Ethics

Only run Recon Forge against assets you own or are explicitly authorised to
test. The authors disclaim any responsibility for misuse.

## License

MIT — see [LICENSE](LICENSE).
