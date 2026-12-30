"""Find and parse Xray/V2Ray share links (vless, vmess, trojan, ss)."""

from __future__ import annotations

import base64
import binascii
import json
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, quote, unquote, urlsplit

LINK_RE = re.compile(r"""(?i)\b(?:vless|vmess|trojan|ss)://[^\s"'<>]+""")
UUID_RE = re.compile(
    r"^[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Node:
    """One parsed proxy link.

    ``path_or_sni`` is the websocket/grpc path or the SNI when present; it
    is part of the dedup key together with protocol, host and port.
    """

    protocol: str
    host: str
    port: int
    path_or_sni: str
    link: str
    remark: str

    @property
    def dedup_key(self):
        return (self.protocol, self.host, self.port, self.path_or_sni)


def b64decode_text(data):
    """Decode standard or URL-safe base64 text, or return None."""
    cleaned = "".join(data.split()).replace("-", "+").replace("_", "/")
    cleaned += "=" * (-len(cleaned) % 4)
    try:
        return base64.b64decode(cleaned, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return None


def _find_links(text):
    return [match.group(0) for match in LINK_RE.finditer(text)]


def extract_links(text):
    """Return share links from plain or base64-encoded source text."""
    links = _find_links(text)
    if not links:
        decoded = b64decode_text(text)
        if decoded:
            links = _find_links(decoded)
    if not links:
        for line in text.splitlines():
            if "://" not in line:
                decoded = b64decode_text(line)
                if decoded:
                    links.extend(_find_links(decoded))
    return links


def _remark(link):
    if "#" not in link:
        return ""
    return unquote(link.split("#", 1)[1])


def _body(link):
    return link.split("://", 1)[1].split("#", 1)[0].strip()


def _to_port(value):
    if isinstance(value, bool):
        return None
    try:
        port = int(str(value).strip())
    except ValueError:
        return None
    return port if 0 < port < 65536 else None


def _parse_url(scheme, link):
    """Parse vless:// or trojan:// links."""
    if scheme not in ("vless", "trojan"):
        return None
    parts = urlsplit(link)
    host = (parts.hostname or "").lower()
    port = parts.port  # raises ValueError for out-of-range ports
    user = unquote(parts.username or "")
    if not host or not port:
        return None
    if scheme == "vless" and not UUID_RE.match(user):
        return None
    if scheme == "trojan" and not user:
        return None
    query = parse_qs(parts.query)

    def first(name):
        values = query.get(name)
        return values[0] if values else ""

    path = first("path") or first("serviceName")
    sni = first("sni") or first("host")
    return Node(scheme, host, port, path or sni, link, _remark(link))


def _parse_vmess(link):
    text = b64decode_text(_body(link))
    if not text:
        return None
    data = json.loads(text)
    if not isinstance(data, dict):
        return None
    host = str(data.get("add", "")).strip().lower()
    port = _to_port(data.get("port", ""))
    uid = str(data.get("id", "")).strip()
    if not host or port is None or not UUID_RE.match(uid):
        return None
    tag = data.get("path") or data.get("sni") or data.get("host") or ""
    return Node("vmess", host, port, str(tag), link, str(data.get("ps", "")))


def _parse_ss(link):
    """Parse SIP002 (base64 userinfo) and legacy (all base64) ss:// links."""
    body = _body(link).split("?", 1)[0].rstrip("/")
    if "@" in body:
        userinfo, _, hostport = body.rpartition("@")
        if ":" not in unquote(userinfo):
            decoded = b64decode_text(userinfo)
            if not decoded:
                return None
            userinfo = decoded
    else:
        decoded = b64decode_text(body)
        if not decoded or "@" not in decoded:
            return None
        userinfo, _, hostport = decoded.rpartition("@")
    method, sep, password = unquote(userinfo).partition(":")
    if not method or not sep or not password:
        return None
    parts = urlsplit("//" + hostport.split("/", 1)[0])
    host = (parts.hostname or "").lower()
    port = parts.port
    if not host or not port:
        return None
    return Node("ss", host, port, "", link, _remark(link))


def parse_link(link):
    """Parse one share link into a Node, or return None if invalid."""
    scheme = link.split("://", 1)[0].lower()
    try:
        if scheme == "vmess":
            return _parse_vmess(link)
        if scheme == "ss":
            return _parse_ss(link)
        return _parse_url(scheme, link)
    except ValueError:
        return None


def parse_text(text):
    """Extract and parse every valid node in a fetched source file."""
    nodes = []
    for link in extract_links(text):
        node = parse_link(link)
        if node is not None:
            nodes.append(node)
    return nodes


def dedupe(nodes):
    """Keep the first node for each (protocol, host, port, path/sni)."""
    unique = {}
    for node in nodes:
        unique.setdefault(node.dedup_key, node)
    return list(unique.values())


def rename_link(node, name):
    """Return the node's link with its #remark (or vmess ps) set to name."""
    if node.protocol == "vmess":
        data = json.loads(b64decode_text(_body(node.link)))
        data["ps"] = name
        raw = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
        return "vmess://" + base64.b64encode(raw.encode("utf-8")).decode()
    return node.link.split("#", 1)[0] + "#" + quote(name, safe="")
