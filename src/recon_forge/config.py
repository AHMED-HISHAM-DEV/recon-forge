"""Configuration loader.

Configuration can come from, in order of precedence:

1. Explicit CLI flags.
2. A YAML config file (``--config``).
3. Environment variables (``RECON_FORGE_*`` / ``SHODAN_API_KEY`` / …).
4. Built-in defaults.

Secrets (API keys) are **never** embedded in the YAML file; the loader only
reads them from the environment so that configs are safe to commit.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

SECRET_ENV_KEYS: dict[str, str] = {
    "shodan": "SHODAN_API_KEY",
    "binaryedge": "BINARYEDGE_API_KEY",
    "securitytrails": "SECURITYTRAILS_API_KEY",
    "virustotal": "VIRUSTOTAL_API_KEY",
    "chaos": "CHAOS_API_KEY",
}


@dataclass(slots=True)
class HttpConfig:
    timeout: float = 15.0
    max_retries: int = 3
    retry_backoff: float = 0.5
    concurrency: int = 50
    user_agent: str = "recon-forge/0.1 (+https://github.com/AHMED-HISHAM-DEV/recon-forge)"
    verify_tls: bool = False
    follow_redirects: bool = True


@dataclass(slots=True)
class DnsConfig:
    resolvers: list[str] = field(
        default_factory=lambda: [
            "1.1.1.1",
            "8.8.8.8",
            "9.9.9.9",
            "1.0.0.1",
        ]
    )
    timeout: float = 5.0
    concurrency: int = 100
    record_types: list[str] = field(
        default_factory=lambda: ["A", "AAAA", "CNAME", "MX", "TXT", "NS", "SOA", "SRV", "CAA"]
    )


@dataclass(slots=True)
class SubdomainConfig:
    max_subdomains: int = 10_000
    wordlist: Path | None = None
    use_crtsh: bool = True
    use_hackertarget: bool = True
    use_otx: bool = True
    use_wayback: bool = True
    use_permutations: bool = True
    permutation_wordlist: Path | None = None
    external_tools: list[str] = field(default_factory=lambda: ["subfinder", "amass"])


@dataclass(slots=True)
class ValidationConfig:
    ports: list[int] = field(default_factory=lambda: [80, 443, 8080, 8443])
    concurrency: int = 100
    timeout: float = 10.0
    prefer_httpx: bool = True


@dataclass(slots=True)
class CrawlerConfig:
    max_depth: int = 2
    max_pages_per_host: int = 50
    concurrency: int = 10
    respect_robots: bool = True


@dataclass(slots=True)
class OutputConfig:
    directory: Path = Path("reports")
    formats: list[str] = field(default_factory=lambda: ["json", "markdown"])


@dataclass(slots=True)
class Config:
    http: HttpConfig = field(default_factory=HttpConfig)
    dns: DnsConfig = field(default_factory=DnsConfig)
    subdomains: SubdomainConfig = field(default_factory=SubdomainConfig)
    validation: ValidationConfig = field(default_factory=ValidationConfig)
    crawler: CrawlerConfig = field(default_factory=CrawlerConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    api_keys: dict[str, str] = field(default_factory=dict)
    scope: list[str] = field(default_factory=list)
    modules: list[str] | None = None  # None = all registered modules

    @classmethod
    def load(cls, path: Path | None = None) -> Config:
        data: dict[str, Any] = {}
        if path is not None:
            data = yaml.safe_load(path.read_text()) or {}
        cfg = cls._from_dict(data)
        cfg._load_api_keys()
        return cfg

    @classmethod
    def _from_dict(cls, data: dict[str, Any]) -> Config:
        cfg = cls()
        if http := data.get("http"):
            cfg.http = HttpConfig(**http)
        if dns := data.get("dns"):
            cfg.dns = DnsConfig(**dns)
        if sub := data.get("subdomains"):
            if sub.get("wordlist"):
                sub["wordlist"] = Path(sub["wordlist"])
            if sub.get("permutation_wordlist"):
                sub["permutation_wordlist"] = Path(sub["permutation_wordlist"])
            cfg.subdomains = SubdomainConfig(**sub)
        if val := data.get("validation"):
            cfg.validation = ValidationConfig(**val)
        if crawl := data.get("crawler"):
            cfg.crawler = CrawlerConfig(**crawl)
        if out := data.get("output"):
            if "directory" in out:
                out["directory"] = Path(out["directory"])
            cfg.output = OutputConfig(**out)
        if scope := data.get("scope"):
            cfg.scope = list(scope)
        if modules := data.get("modules"):
            cfg.modules = list(modules)
        return cfg

    def _load_api_keys(self) -> None:
        for name, env_var in SECRET_ENV_KEYS.items():
            if value := os.environ.get(env_var):
                self.api_keys[name] = value

    def api_key(self, provider: str) -> str | None:
        return self.api_keys.get(provider)
