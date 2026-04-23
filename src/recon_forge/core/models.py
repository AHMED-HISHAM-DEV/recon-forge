"""Core domain models used across the framework."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class Phase(StrEnum):
    """Reconnaissance phases, executed in order."""

    PASSIVE = "passive"
    EXPANSION = "expansion"
    VALIDATION = "validation"
    FINGERPRINTING = "fingerprinting"
    CRAWLING = "crawling"

    @classmethod
    def ordered(cls) -> list[Phase]:
        return [cls.PASSIVE, cls.EXPANSION, cls.VALIDATION, cls.FINGERPRINTING, cls.CRAWLING]


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(slots=True)
class Target:
    """A reconnaissance target (root domain)."""

    domain: str
    scope: list[str] = field(default_factory=list)

    def in_scope(self, host: str) -> bool:
        host = host.lower().rstrip(".")
        if host == self.domain or host.endswith("." + self.domain):
            return True
        return any(host == s or host.endswith("." + s) for s in self.scope)


@dataclass(slots=True)
class Host:
    """A discovered host and everything we learn about it."""

    hostname: str
    ip_addresses: set[str] = field(default_factory=set)
    sources: set[str] = field(default_factory=set)
    alive: bool | None = None
    ports: set[int] = field(default_factory=set)
    http: dict[str, Any] = field(default_factory=dict)
    technologies: set[str] = field(default_factory=set)
    headers: dict[str, str] = field(default_factory=dict)
    endpoints: set[str] = field(default_factory=set)
    js_files: set[str] = field(default_factory=set)
    parameters: set[str] = field(default_factory=set)
    discovered_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def merge(self, other: Host) -> None:
        self.ip_addresses |= other.ip_addresses
        self.sources |= other.sources
        if other.alive is not None:
            self.alive = other.alive
        self.ports |= other.ports
        self.http.update(other.http)
        self.technologies |= other.technologies
        self.headers.update(other.headers)
        self.endpoints |= other.endpoints
        self.js_files |= other.js_files
        self.parameters |= other.parameters


@dataclass(slots=True)
class Finding:
    """A notable observation worth reporting."""

    title: str
    description: str
    severity: Severity = Severity.INFO
    host: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)
    module: str = ""
    discovered_at: datetime = field(default_factory=lambda: datetime.now(UTC))
