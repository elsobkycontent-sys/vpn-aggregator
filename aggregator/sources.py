"""Source list for the aggregator.

Every URL here was checked with curl and returned HTTP 200 when the
project was built. To add a source, append it to SOURCES or put one raw
URL per line in the file named by the EXTRA_SOURCES environment variable
(default: extra_sources.txt in the repository root). Lines starting with
"#" are comments. Order matters: earlier sources win when the same node
appears twice, and when the MAX_CHECK cap is reached.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EXTRA_FILE = ROOT / "extra_sources.txt"

SOLI = "https://raw.githubusercontent.com/SoliSpirit/v2ray-configs/main/"
POG7X = "https://raw.githubusercontent.com/pog7x/vpn-configs/master/"
MOHAMMAD = (
    "https://raw.githubusercontent.com/MohammadBahemmat/V2ray-Collector/main/"
)


class Source(NamedTuple):
    name: str
    url: str


_SOLI_COUNTRIES = (
    "Saudi_Arabia",
    "United_Arab_Emirates",
    "Iraq",
    "Türkiye",
    "Germany",
    "Netherlands",
    "France",
    "Italy",
    "Romania",
    "Finland",
    "United_Kingdom",
)

_POG7X_MIRROR = (
    31,
    47,
    32,
    16,
    18,
    34,
    33,
    30,
    35,
    28,
    6,
    41,
    49,
    43,
    23,
    26,
    13,
    9,
    39,
    25,
    27,
    8,
    37,
    4,
    11,
    22,
    15,
    5,
    7,
    24,
    17,
    20,
    19,
    36,
    12,
)

_MOHAMMAD_FILES = (
    "all_servers.txt",
    "Tested.txt",
    "servers/vless_servers.txt",
    "servers/vmess_servers.txt",
    "servers/trojan_servers.txt",
    "servers/ss_servers.txt",
)

_EXTRA = (
    (
        "free18/v2ray",
        "https://raw.githubusercontent.com/free18/v2ray/refs/heads/main/v.txt",
    ),
    (
        "Pawdroid/free-servers",
        "https://raw.githubusercontent.com/Pawdroid/Free-servers/refs/heads/main/sub",
    ),
    (
        "roosterkid/openproxylist",
        "https://raw.githubusercontent.com/roosterkid/openproxylist/main/V2RAY_RAW.txt",
    ),
    (
        "mohamadfg-dev/vless",
        "https://raw.githubusercontent.com/mohamadfg-dev/telegram-v2ray-configs-collector/refs/heads/main/category/vless.txt",
    ),
    (
        "igareck/black-vless",
        "https://github.com/igareck/vpn-configs-for-russia/raw/refs/heads/main/BLACK_VLESS_RUS.txt",
    ),
    (
        "V2RayRoot/vless",
        "https://raw.githubusercontent.com/V2RayRoot/V2RayConfig/refs/heads/main/Config/vless.txt",
    ),
    (
        "CidVpn/general",
        "https://raw.githubusercontent.com/CidVpn/cid-vpn-config/refs/heads/main/general.txt",
    ),
    (
        "acymz/AutoVPN",
        "https://raw.githubusercontent.com/acymz/AutoVPN/refs/heads/main/data/V2.txt",
    ),
    (
        "youfoundamin/mixed-iran",
        "https://raw.githubusercontent.com/youfoundamin/V2rayCollector/main/mixed_iran.txt",
    ),
    (
        "wuqb2i4f/mix-uri",
        "https://raw.githubusercontent.com/wuqb2i4f/xray-config-toolkit/main/output/base64/mix-uri",
    ),
    (
        "miladtahanian/V2RayCFGDumper",
        "https://raw.githubusercontent.com/miladtahanian/V2RayCFGDumper/refs/heads/main/sub.txt",
    ),
    (
        "miladtahanian/mixed-iran",
        "https://raw.githubusercontent.com/miladtahanian/Config-Collector/refs/heads/main/mixed_iran.txt",
    ),
    (
        "Mr-Meshky/vless",
        "https://github.com/Mr-Meshky/vify/raw/refs/heads/main/configs/vless.txt",
    ),
    (
        "MhdiTaheri/mix-py",
        "https://github.com/MhdiTaheri/V2rayCollector_Py/raw/refs/heads/main/sub/Mix/mix.txt",
    ),
    (
        "MhdiTaheri/mix",
        "https://github.com/MhdiTaheri/V2rayCollector/raw/refs/heads/main/sub/mix",
    ),
    (
        "Argh94/all-config",
        "https://github.com/Argh94/Proxy-List/raw/refs/heads/main/All_Config.txt",
    ),
)


def _builtin_sources():
    sources = [
        Source(f"solispirit/{name}", SOLI + f"Countries/{name}.txt")
        for name in _SOLI_COUNTRIES
    ]
    sources.append(Source("solispirit/all_configs", SOLI + "all_configs.txt"))
    sources.extend(
        Source(f"MohammadBahemmat/{path}", MOHAMMAD + path)
        for path in _MOHAMMAD_FILES
    )
    sources.extend(
        Source(
            f"pog7x/githubmirror-{number}", f"{POG7X}githubmirror/{number}.txt"
        )
        for number in _POG7X_MIRROR
    )
    sources.extend(Source(name, url) for name, url in _EXTRA)
    return sources


SOURCES = tuple(_builtin_sources())


def load_extra(path=None):
    """Read extra sources: one raw URL per line, optional '# comment'."""
    path = Path(path or os.environ.get("EXTRA_SOURCES", DEFAULT_EXTRA_FILE))
    if not path.is_file():
        return []
    extra = []
    for line in path.read_text(encoding="utf-8").splitlines():
        url = line.strip()
        if url and not url.startswith("#"):
            extra.append(Source(f"extra/{len(extra) + 1}", url))
    return extra


def all_sources():
    return list(SOURCES) + load_extra()
