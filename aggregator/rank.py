"""Tier, sort and name the reachable nodes."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from aggregator.parse import Node

MENA_TR = ("SA", "AE", "EG", "BH", "KW", "QA", "OM", "JO", "IQ", "TR")
EU = ("DE", "NL", "FR", "IT", "RO", "FI", "GB")


def tier_and_position(country):
    """Return (tier, position inside the tier) for an ISO country code."""
    if country in MENA_TR:
        return 0, MENA_TR.index(country)
    if country in EU:
        return 1, EU.index(country)
    return 2, 0


@dataclass
class Entry:
    node: Node
    ip: str
    latency_ms: int
    country: str
    tier: int
    position: int
    name: str = ""

    def sort_key(self):
        return (
            self.tier,
            self.position,
            self.latency_ms,
            self.node.host,
            self.node.port,
        )


def make_entry(probe, country):
    tier, position = tier_and_position(country)
    return Entry(
        node=probe.node,
        ip=probe.ip,
        latency_ms=probe.latency_ms,
        country=country,
        tier=tier,
        position=position,
    )


def rank(entries):
    """Sort by tier, then country order inside the tier, then latency."""
    return sorted(entries, key=Entry.sort_key)


def assign_names(entries):
    """Give each entry a name like 'SA-01 vless 45ms', numbered per country
    by latency. Returns entries grouped by country, each sorted by latency.
    """
    groups = defaultdict(list)
    for entry in sorted(entries, key=lambda e: (e.latency_ms, e.node.host)):
        groups[entry.country].append(entry)
    counter = Counter()
    for country, group in groups.items():
        for entry in group:
            counter[country] += 1
            entry.name = (
                f"{country}-{counter[country]:02d} "
                f"{entry.node.protocol} {entry.latency_ms}ms"
            )
    return groups
