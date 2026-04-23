"""Config loading tests."""

from __future__ import annotations

from pathlib import Path

from recon_forge.config import Config


def test_defaults_are_sane() -> None:
    cfg = Config.load()
    assert cfg.http.concurrency > 0
    assert "A" in cfg.dns.record_types
    assert cfg.subdomains.use_crtsh


def test_yaml_override(tmp_path: Path) -> None:
    path = tmp_path / "cfg.yaml"
    path.write_text(
        """
http:
  concurrency: 7
subdomains:
  use_crtsh: false
  max_subdomains: 5
scope:
  - other.example
"""
    )
    cfg = Config.load(path)
    assert cfg.http.concurrency == 7
    assert cfg.subdomains.use_crtsh is False
    assert cfg.subdomains.max_subdomains == 5
    assert cfg.scope == ["other.example"]


def test_api_keys_come_from_env(monkeypatch) -> None:
    monkeypatch.setenv("SHODAN_API_KEY", "deadbeef")
    monkeypatch.delenv("BINARYEDGE_API_KEY", raising=False)
    cfg = Config.load()
    assert cfg.api_key("shodan") == "deadbeef"
    assert cfg.api_key("binaryedge") is None
