# VPN config aggregator

Collects public Xray/V2Ray share links (VLESS, VMess, Trojan, Shadowsocks),
checks which servers accept a TCP connection, finds the real country of each
server's IP, ranks them and writes the results to `dist/`.

## Outputs

- `dist/top300.txt`: up to 300 links, one per line, renamed `CC-NN protocol Nms`
- `dist/top300.json`: `generated_at`, `counts` and one object per node (rank, protocol, host, port, ip, country, tier, latency_ms, name, link)
- `dist/countries/<CC>.txt`: every reachable node for that country, best latency first

## Run locally

    python -m pip install -r requirements-dev.txt
    python -m aggregator.main
    python -m pytest tests
    ruff check .

## Settings (environment variables)

- `OUT_DIR` (default `dist`), `GEOIP_CACHE_DIR` (default `.cache/geoip`)
- `MAX_CHECK` (30000), `FETCH_TIMEOUT` (20 s), `CHECK_TIMEOUT` (1.5 s), `CHECK_CONCURRENCY` (500)
- `EXTRA_SOURCES` (default `extra_sources.txt`): one raw URL per line, `#` for comments

## GitHub setup

1. Create a repository and push this folder.
2. Settings > Actions > General > Workflow permissions: choose "Read and write permissions".
3. Actions > vpn-aggregator > Run workflow, once. After that it runs every 3 hours.

## Assumptions

- Reachability is a TCP connect from the GitHub runner, not from your network. A node that is alive for the runner may still be blocked for you, and the reverse can happen too.
- A node is "alive" when a TCP connect to its host and port finishes within 1.5 s. This does not test the protocol itself.
- Country comes only from the IP in a GeoLite2 (P3TERX mirror) or DB-IP Lite database. The `#` name and flags in a link are ignored.
- Ranking: MENA/Turkey countries first (SA, AE, EG, BH, KW, QA, OM, JO, IQ, TR), then EU (DE, NL, FR, IT, RO, FI, GB), then everything else. Inside a tier, countries keep the list order above, then latency. So a slower SA node ranks above a faster AE node.
- Dedupe key is (protocol, host, port, path or SNI). The first source in the list wins.
- Sources are read in order and at most MAX_CHECK nodes are checked, so later sources can be cut off on a large day.
- Nodes whose country is unknown are in tier 2 and get no country file.
- `dist/` is committed on every run because `generated_at` changes. If the run finds no reachable node, `dist/` is left as it was.
- Share links are re-labelled. The original server settings are kept; only the name changes.
