"""Resolve the real country of an IP from a cached GeoIP country database."""

from __future__ import annotations

import gzip
import logging
import os
import shutil
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import maxminddb

log = logging.getLogger(__name__)

UNKNOWN = "XX"
DB_NAME = "country.mmdb"
MAX_AGE_SECONDS = 30 * 24 * 3600
TIMEOUT = 60
USER_AGENT = "Mozilla/5.0 (compatible; vpn-config-aggregator/1.0)"


def _dbip_url(month_day):
    return (
        "https://download.db-ip.com/free/dbip-country-lite-"
        f"{month_day.year:04d}-{month_day.month:02d}.mmdb.gz"
    )


def _mirrors(today):
    """Keyless mirrors, tried in order: (label, url, is_gzipped)."""
    last_month = today.replace(day=1) - timedelta(days=1)
    return [
        (
            "P3TERX/GeoLite.mmdb",
            "https://raw.githubusercontent.com/P3TERX/GeoLite.mmdb/"
            "download/GeoLite2-Country.mmdb",
            False,
        ),
        ("DB-IP lite (this month)", _dbip_url(today), True),
        ("DB-IP lite (last month)", _dbip_url(last_month), True),
    ]


def _download(url, dest, gzipped):
    tmp = dest.with_suffix(".part")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        with tmp.open("wb") as out:
            if gzipped:
                with gzip.GzipFile(fileobj=response) as data:
                    shutil.copyfileobj(data, out)
            else:
                shutil.copyfileobj(response, out)
    with maxminddb.open_database(str(tmp)) as reader:
        database_type = reader.metadata().database_type
    if "Country" not in database_type:
        tmp.unlink(missing_ok=True)
        raise ValueError("downloaded file is not a country database")
    os.replace(tmp, dest)


def ensure_database(cache_dir):
    """Return the path of a country database, downloading it when stale.

    A failed download falls back to the cached copy. Returns None when no
    usable database exists at all.
    """
    cache_dir = Path(cache_dir)
    dest = cache_dir / DB_NAME
    if dest.is_file() and time.time() - dest.stat().st_mtime < MAX_AGE_SECONDS:
        log.info("GeoIP: using cached database %s", dest.name)
        return dest
    cache_dir.mkdir(parents=True, exist_ok=True)
    for label, url, gzipped in _mirrors(date.today()):
        try:
            _download(url, dest, gzipped)
        except Exception as exc:  # try the next mirror
            log.warning("GeoIP: %s failed (%s)", label, type(exc).__name__)
            continue
        log.info("GeoIP: downloaded database from %s", label)
        return dest
    if dest.is_file():
        log.warning("GeoIP: downloads failed, using stale cached database")
        return dest
    log.error("GeoIP: no database available, all countries are %s", UNKNOWN)
    return None


def lookup_countries(ips, database_path):
    """Map each IP to an ISO alpha-2 country code (UNKNOWN if not found)."""
    ips = set(ips)
    if database_path is None:
        return {ip: UNKNOWN for ip in ips}
    countries = {}
    with maxminddb.open_database(str(database_path)) as reader:
        for ip in ips:
            try:
                record = reader.get(ip) or {}
            except ValueError:
                record = {}
            code = (record.get("country") or {}).get("iso_code")
            if not code:
                code = (record.get("registered_country") or {}).get("iso_code")
            countries[ip] = code.upper() if code else UNKNOWN
    return countries
