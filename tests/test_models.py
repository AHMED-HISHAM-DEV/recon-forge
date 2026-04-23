"""Tests for the core domain models."""

from __future__ import annotations

from recon_forge.core.models import Host, Phase, Target


def test_phase_ordered_contains_all_phases() -> None:
    assert set(Phase.ordered()) == set(Phase)
    # PASSIVE must come first, CRAWLING last.
    ordered = Phase.ordered()
    assert ordered[0] == Phase.PASSIVE
    assert ordered[-1] == Phase.CRAWLING


def test_target_in_scope_matches_root_and_subs() -> None:
    target = Target(domain="example.com", scope=["example.org"])
    assert target.in_scope("example.com")
    assert target.in_scope("api.example.com")
    assert target.in_scope("deep.api.example.com")
    assert target.in_scope("example.org")
    assert target.in_scope("www.example.org")
    assert not target.in_scope("evil.com")
    assert not target.in_scope("notexample.com")


def test_host_merge_unions_sets_and_updates_alive() -> None:
    a = Host(hostname="api.example.com", ip_addresses={"1.1.1.1"}, sources={"dns"})
    b = Host(
        hostname="api.example.com",
        ip_addresses={"1.1.1.2"},
        sources={"crtsh"},
        alive=True,
        ports={443},
        technologies={"Nginx"},
    )
    a.merge(b)
    assert a.ip_addresses == {"1.1.1.1", "1.1.1.2"}
    assert a.sources == {"dns", "crtsh"}
    assert a.alive is True
    assert a.ports == {443}
    assert "Nginx" in a.technologies
