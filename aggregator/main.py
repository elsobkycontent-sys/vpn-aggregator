"""Run the pipeline: fetch, parse, dedupe, check, geolocate, rank, write."""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from aggregator import check, fetch, geo, output, parse, rank, sources

log = logging.getLogger("aggregator")

ROOT = Path(__file__).resolve().parent.parent


def _env_int(name, default):
    return int(os.environ.get(name, default))


def _env_float(name, default):
    return float(os.environ.get(name, default))


def _log_table(results, parsed_counts):
    lines = ["source                               status  bytes   parsed"]
    for result, parsed in zip(results, parsed_counts):
        status = "ok" if result.ok else f"fail:{result.error}"
        lines.append(
            f"{result.source.name[:36]:<36} {status[:14]:<14} "
            f"{result.size:>7} {parsed:>8}"
        )
    log.info("\n%s", "\n".join(lines))


def run(out_dir, cache_dir):
    max_check = _env_int("MAX_CHECK", 30000)
    fetch_timeout = _env_float("FETCH_TIMEOUT", 20)
    check_timeout = _env_float("CHECK_TIMEOUT", 1.5)
    check_concurrency = _env_int("CHECK_CONCURRENCY", 500)

    results = fetch.fetch_all(sources.all_sources(), timeout=fetch_timeout)
    sources_ok = sum(1 for r in results if r.ok)

    parsed_counts = []
    nodes = []
    for result in results:
        if not result.ok:
            parsed_counts.append(0)
            continue
        try:
            found = parse.parse_text(result.text)
        except Exception as exc:  # bad content must not stop the run
            log.warning(
                "parse failed: %s (%s)", result.source.name, type(exc).__name__
            )
            found = []
        parsed_counts.append(len(found))
        nodes.extend(found)
    _log_table(results, parsed_counts)

    unique = parse.dedupe(nodes)
    candidates = unique[:max_check]
    log.info(
        "parsed=%d unique=%d checking=%d sources_ok=%d/%d",
        len(nodes),
        len(unique),
        len(candidates),
        sources_ok,
        len(results),
    )

    probes = check.run_checks(
        candidates, concurrency=check_concurrency, timeout=check_timeout
    )
    log.info("tcp alive=%d of %d checked", len(probes), len(candidates))

    database = geo.ensure_database(cache_dir)
    countries = geo.lookup_countries({p.ip for p in probes}, database)
    entries = [
        rank.make_entry(probe, countries.get(probe.ip, geo.UNKNOWN))
        for probe in probes
    ]
    if not entries:
        log.error("no reachable nodes: dist/ was not changed")
        return 1

    ranked = rank.rank(entries)
    groups = rank.assign_names(entries)
    tiers = [0, 0, 0]
    for entry in entries:
        tiers[entry.tier] += 1
    counts = {
        "sources_total": len(results),
        "sources_ok": sources_ok,
        "parsed": len(nodes),
        "unique": len(unique),
        "checked": len(candidates),
        "alive": len(entries),
        "top": min(len(ranked), output.TOP_N),
        "alive_tier0_mena_tr": tiers[0],
        "alive_tier1_eu": tiers[1],
        "alive_tier2_other": tiers[2],
        "countries_with_alive_nodes": len(groups),
    }
    log.info("counts: %s", counts)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    output.write_outputs(out_dir, ranked, groups, counts, generated_at)
    log.info("wrote %s", out_dir)
    return 0


def main():
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    out_dir = Path(os.environ.get("OUT_DIR", ROOT / "dist"))
    cache_dir = Path(
        os.environ.get("GEOIP_CACHE_DIR", ROOT / ".cache" / "geoip")
    )
    return run(out_dir, cache_dir)


if __name__ == "__main__":
    sys.exit(main())
