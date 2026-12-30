"""Offline tests for TCP checks, geo fallback and output files."""

import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aggregator import check, geo, output, rank  # noqa: E402
from aggregator.parse import parse_link  # noqa: E402

UUID = "11111111-2222-3333-4444-555555555555"


def _listener():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    sock.listen(16)
    return sock


def _closed_port():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def test_run_checks_alive_and_dead_against_local_sockets():
    listener = _listener()
    try:
        open_port = listener.getsockname()[1]
        alive = parse_link(f"vless://{UUID}@127.0.0.1:{open_port}#up")
        dead = parse_link(f"vless://{UUID}@127.0.0.1:{_closed_port()}#down")
        probes = check.run_checks([alive, dead], timeout=1.5)
    finally:
        listener.close()
    assert [p.node for p in probes] == [alive]
    assert probes[0].ip == "127.0.0.1"
    assert probes[0].latency_ms >= 1


def test_run_checks_empty_input():
    assert check.run_checks([]) == []


def test_lookup_countries_without_database_returns_unknown():
    result = geo.lookup_countries({"8.8.8.8"}, None)
    assert result.get("8.8.8.8", geo.UNKNOWN) == geo.UNKNOWN


def test_write_outputs_files_and_names(tmp_path):
    node = parse_link(f"vless://{UUID}@1.2.3.4:443#raw-name")
    probe = check.Probe(node=node, ip="1.2.3.4", latency_ms=42)
    entry = rank.make_entry(probe, "SA")
    ranked = rank.rank([entry])
    groups = rank.assign_names([entry])
    counts = {"alive": 1, "top": 1}
    output.write_outputs(
        tmp_path, ranked, groups, counts, "2026-01-01T00:00:00Z"
    )

    lines = (tmp_path / "top300.txt").read_text().splitlines()
    assert len(lines) == 1
    assert lines[0].endswith("#SA-01%20vless%2042ms")
    assert (tmp_path / "countries" / "SA.txt").read_text() == lines[0] + "\n"

    import json

    payload = json.loads((tmp_path / "top300.json").read_text())
    assert payload["counts"] == counts
    assert payload["nodes"][0]["country"] == "SA"
    assert payload["nodes"][0]["rank"] == 1
