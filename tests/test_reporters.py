"""Reporter tests."""

from __future__ import annotations

import json
from pathlib import Path

from recon_forge.core.context import ReconContext
from recon_forge.core.events import EventBus
from recon_forge.core.models import Finding, Host, Severity, Target
from recon_forge.reporters.json_reporter import JsonReporter
from recon_forge.reporters.markdown_reporter import MarkdownReporter


def _sample_ctx() -> ReconContext:
    from recon_forge.config import Config

    ctx = ReconContext(target=Target(domain="example.com"), config=Config(), bus=EventBus())
    ctx.hosts["example.com"] = Host(
        hostname="example.com",
        ip_addresses={"93.184.216.34"},
        sources={"dns"},
        alive=True,
        ports={443},
        technologies={"Nginx"},
    )
    ctx.findings.append(
        Finding(
            title="Missing SPF record",
            description="No SPF record was found.",
            severity=Severity.LOW,
            host="example.com",
            module="dns",
        )
    )
    return ctx


def test_json_reporter_serialises_sets_and_enums(tmp_path: Path) -> None:
    ctx = _sample_ctx()
    path = JsonReporter().write(ctx, tmp_path)
    data = json.loads(path.read_text())
    assert data["target"]["domain"] == "example.com"
    assert data["summary"]["live_hosts"] == 1
    [host] = data["hosts"]
    assert host["ip_addresses"] == ["93.184.216.34"]
    assert host["technologies"] == ["Nginx"]
    [finding] = data["findings"]
    assert finding["severity"] == "low"


def test_markdown_reporter_produces_expected_sections(tmp_path: Path) -> None:
    ctx = _sample_ctx()
    path = MarkdownReporter().write(ctx, tmp_path)
    body = path.read_text()
    assert "# Reconnaissance Report — `example.com`" in body
    assert "## Findings" in body
    assert "Missing SPF record" in body
    assert "## Discovered Hosts" in body
    assert "`example.com`" in body
