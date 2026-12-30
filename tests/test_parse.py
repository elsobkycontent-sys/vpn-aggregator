"""Offline tests for link parsing, base64 decoding and dedup."""

import base64
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aggregator import parse  # noqa: E402

UUID = "11111111-2222-3333-4444-555555555555"


def _b64(text):
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def test_vless_fields_and_remark_ignored_for_host():
    link = (
        f"vless://{UUID}@1.2.3.4:443?security=reality"
        "&sni=example.com&path=%2Fws#DE%20fake-flag"
    )
    node = parse.parse_link(link)
    assert node.protocol == "vless"
    assert (node.host, node.port) == ("1.2.3.4", 443)
    assert node.path_or_sni == "/ws"
    assert node.remark == "DE fake-flag"


def test_vless_sni_used_when_no_path():
    link = f"vless://{UUID}@Example.COM:8443?sni=cdn.test.org#x"
    node = parse.parse_link(link)
    assert node.host == "example.com"
    assert node.path_or_sni == "cdn.test.org"


def test_vless_rejects_bad_uuid_and_port():
    assert parse.parse_link("vless://not-a-uuid@1.2.3.4:443") is None
    assert parse.parse_link(f"vless://{UUID}@1.2.3.4:70000") is None
    assert parse.parse_link(f"vless://{UUID}@1.2.3.4:0") is None


def test_ipv6_host_is_parsed():
    node = parse.parse_link(f"vless://{UUID}@[2001:db8::1]:443")
    assert node.host == "2001:db8::1"
    assert node.port == 443


def test_vmess_base64_json():
    data = {
        "v": "2",
        "ps": "old name",
        "add": "5.6.7.8",
        "port": "2053",
        "id": UUID,
        "net": "ws",
        "path": "/vm",
    }
    link = "vmess://" + _b64(json.dumps(data))
    node = parse.parse_link(link)
    assert node.protocol == "vmess"
    assert (node.host, node.port) == ("5.6.7.8", 2053)
    assert node.path_or_sni == "/vm"
    assert node.remark == "old name"


def test_vmess_invalid_base64_and_missing_id():
    assert parse.parse_link("vmess://%%%not-base64") is None
    no_id = _b64(json.dumps({"add": "5.6.7.8", "port": 443}))
    assert parse.parse_link("vmess://" + no_id) is None


def test_trojan_requires_password():
    node = parse.parse_link("trojan://secret@9.9.9.9:443?sni=a.b#T")
    assert node.protocol == "trojan"
    assert node.path_or_sni == "a.b"
    assert parse.parse_link("trojan://@9.9.9.9:443") is None


def test_ss_sip002_with_base64_userinfo():
    userinfo = _b64("aes-256-gcm:pass123")
    node = parse.parse_link(f"ss://{userinfo}@10.0.0.1:8388/?plugin=x#SS")
    assert node.protocol == "ss"
    assert (node.host, node.port) == ("10.0.0.1", 8388)
    assert node.remark == "SS"


def test_ss_legacy_fully_base64():
    body = _b64("chacha20-ietf-poly1305:pw@10.0.0.2:1080")
    node = parse.parse_link(f"ss://{body}#legacy")
    assert (node.host, node.port) == ("10.0.0.2", 1080)


def test_ss_plain_userinfo():
    node = parse.parse_link("ss://aes-128-gcm:pw%21@10.0.0.3:9000")
    assert (node.host, node.port) == ("10.0.0.3", 9000)


def test_extract_links_from_base64_blob():
    text = "\n".join(
        [
            "trojan://a@1.1.1.1:443#one",
            "ss://" + _b64("aes-256-gcm:pw") + "@2.2.2.2:443",
        ]
    )
    blob = _b64(text)
    links = parse.extract_links(blob)
    assert len(links) == 2
    assert [parse.parse_link(x).host for x in links] == ["1.1.1.1", "2.2.2.2"]


def test_extract_links_from_mixed_text_and_skips_junk():
    text = "hello\ntrojan://a@1.1.1.1:443#x\nvless://bad\n"
    nodes = parse.parse_text(text)
    assert [n.protocol for n in nodes] == ["trojan"]


def test_dedupe_by_protocol_host_port_and_path_or_sni():
    text = "\n".join(
        [
            f"vless://{UUID}@1.2.3.4:443?path=%2Fws#first",
            f"vless://{UUID}@1.2.3.4:443?path=%2Fws#second",
            f"vless://{UUID}@1.2.3.4:443?path=%2Fother#third",
            "trojan://a@1.2.3.4:443#other-protocol",
        ]
    )
    unique = parse.dedupe(parse.parse_text(text))
    assert len(unique) == 3
    assert unique[0].remark == "first"


def test_rename_link_for_plain_and_vmess():
    node = parse.parse_link(f"vless://{UUID}@1.2.3.4:443#old")
    assert parse.rename_link(node, "SA-01 vless 45ms").endswith(
        "#SA-01%20vless%2045ms"
    )
    data = {"add": "5.6.7.8", "port": 443, "id": UUID, "ps": "old"}
    vmess = parse.parse_link("vmess://" + _b64(json.dumps(data)))
    renamed = parse.rename_link(vmess, "DE-01 vmess 12ms")
    body = renamed.split("://", 1)[1]
    assert json.loads(base64.b64decode(body))["ps"] == "DE-01 vmess 12ms"
