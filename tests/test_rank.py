"""Offline tests for tiering, ranking and naming."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aggregator import geo, rank  # noqa: E402
from aggregator.parse import Node  # noqa: E402


def _entry(country, latency, host="1.1.1.1", protocol="vless"):
    node = Node(protocol, host, 443, "", "vless://x", "")
    return rank.Entry(
        node=node,
        ip=host,
        latency_ms=latency,
        country=country,
        tier=rank.tier_and_position(country)[0],
        position=rank.tier_and_position(country)[1],
    )


def test_tiers():
    assert rank.tier_and_position("SA") == (0, 0)
    assert rank.tier_and_position("TR") == (0, 9)
    assert rank.tier_and_position("DE") == (1, 0)
    assert rank.tier_and_position("GB") == (1, 6)
    assert rank.tier_and_position("US") == (2, 0)
    assert rank.tier_and_position(geo.UNKNOWN) == (2, 0)


def test_rank_is_tier_then_country_order_then_latency():
    entries = [
        _entry("US", 10),
        _entry("DE", 20),
        _entry("AE", 90),
        _entry("SA", 300),
        _entry("SA", 50),
        _entry("NL", 5),
    ]
    order = [(e.country, e.latency_ms) for e in rank.rank(entries)]
    assert order == [
        ("SA", 50),
        ("SA", 300),
        ("AE", 90),
        ("DE", 20),
        ("NL", 5),
        ("US", 10),
    ]


def test_names_are_numbered_per_country_by_latency():
    entries = [_entry("SA", 80), _entry("SA", 40), _entry("DE", 7)]
    groups = rank.assign_names(entries)
    assert [e.name for e in groups["SA"]] == [
        "SA-01 vless 40ms",
        "SA-02 vless 80ms",
    ]
    assert groups["DE"][0].name == "DE-01 vless 7ms"
