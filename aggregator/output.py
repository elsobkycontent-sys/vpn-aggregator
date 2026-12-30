"""Write dist/top300.txt, dist/top300.json and dist/countries/<CC>.txt."""

from __future__ import annotations

import json
from pathlib import Path

from aggregator.parse import rename_link

TOP_N = 300


def _write(path, text):
    path.write_text(text, encoding="utf-8")


def write_outputs(out_dir, ranked, groups, counts, generated_at):
    out_dir = Path(out_dir)
    countries_dir = out_dir / "countries"
    countries_dir.mkdir(parents=True, exist_ok=True)

    top = ranked[:TOP_N]
    links = [rename_link(entry.node, entry.name) for entry in top]
    _write(out_dir / "top300.txt", "\n".join(links) + "\n")

    nodes = []
    for rank_no, (entry, link) in enumerate(zip(top, links), start=1):
        nodes.append(
            {
                "rank": rank_no,
                "protocol": entry.node.protocol,
                "host": entry.node.host,
                "port": entry.node.port,
                "ip": entry.ip,
                "country": entry.country,
                "tier": entry.tier,
                "latency_ms": entry.latency_ms,
                "name": entry.name,
                "link": link,
            }
        )
    payload = {
        "generated_at": generated_at,
        "counts": counts,
        "nodes": nodes,
    }
    _write(
        out_dir / "top300.json",
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
    )

    for old in countries_dir.glob("*.txt"):
        old.unlink()
    for country, group in sorted(groups.items()):
        lines = [rename_link(e.node, e.name) for e in group]
        _write(countries_dir / f"{country}.txt", "\n".join(lines) + "\n")
