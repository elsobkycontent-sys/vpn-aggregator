"""Download source files with a timeout, a User-Agent and one retry."""

from __future__ import annotations

import logging
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import quote

from aggregator.sources import Source

log = logging.getLogger(__name__)

USER_AGENT = "Mozilla/5.0 (compatible; vpn-config-aggregator/1.0)"
MAX_BYTES = 40 * 1024 * 1024
RETRIES = 1


@dataclass
class Fetched:
    source: Source
    ok: bool = False
    text: str = ""
    size: int = 0
    error: str = ""


def _get(url, timeout):
    request = urllib.request.Request(
        quote(url, safe=":/?=&%#+@,;!$'()*~"),
        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("response too large")
    return data


def _describe(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    return type(exc).__name__


def fetch_one(source, timeout):
    error = ""
    for _ in range(RETRIES + 1):
        try:
            data = _get(source.url, timeout)
        except Exception as exc:  # a bad source must never stop the run
            error = _describe(exc)
            continue
        return Fetched(source, True, data.decode("utf-8", "ignore"), len(data))
    return Fetched(source, error=error)


def fetch_all(sources, timeout=20.0, workers=8):
    """Fetch all sources concurrently; results keep the source order."""
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda s: fetch_one(s, timeout), sources))
    for result in results:
        if not result.ok:
            log.warning(
                "source failed: %s (%s)", result.source.name, result.error
            )
    return results
