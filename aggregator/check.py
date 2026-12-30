"""Resolve each host once, then run fast concurrent TCP reachability checks."""

from __future__ import annotations

import asyncio
import socket
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from aggregator.parse import Node


@dataclass
class Probe:
    node: Node
    ip: str
    latency_ms: int


async def _resolve_hosts(hosts, concurrency, timeout):
    loop = asyncio.get_running_loop()
    semaphore = asyncio.Semaphore(concurrency)

    async def resolve(host):
        async with semaphore:
            try:
                infos = await asyncio.wait_for(
                    loop.getaddrinfo(host, None, type=socket.SOCK_STREAM),
                    timeout,
                )
            except (OSError, asyncio.TimeoutError, UnicodeError, ValueError):
                return host, None
        addresses = [info[4][0] for info in infos]
        ipv4 = [address for address in addresses if ":" not in address]
        return host, (ipv4 or addresses or [None])[0]

    pairs = await asyncio.gather(*(resolve(host) for host in hosts))
    return dict(pairs)


async def _tcp_latency(ip, port, timeout):
    loop = asyncio.get_running_loop()
    started = loop.time()
    try:
        _reader, writer = await asyncio.wait_for(
            asyncio.open_connection(ip, port), timeout
        )
    except (OSError, asyncio.TimeoutError, ValueError):
        return None
    elapsed_ms = (loop.time() - started) * 1000
    writer.close()
    return max(1, round(elapsed_ms))


async def _run(nodes, concurrency, timeout, dns_concurrency, dns_timeout):
    loop = asyncio.get_running_loop()
    loop.set_default_executor(ThreadPoolExecutor(max_workers=dns_concurrency))
    hosts = sorted({node.host for node in nodes})
    ips = await _resolve_hosts(hosts, dns_concurrency, dns_timeout)
    semaphore = asyncio.Semaphore(concurrency)

    async def probe(node):
        ip = ips.get(node.host)
        if not ip:
            return None
        async with semaphore:
            latency = await _tcp_latency(ip, node.port, timeout)
        if latency is None:
            return None
        return Probe(node, ip, latency)

    results = await asyncio.gather(*(probe(node) for node in nodes))
    return [result for result in results if result is not None]


def run_checks(
    nodes, concurrency=500, timeout=1.5, dns_concurrency=200, dns_timeout=3.0
):
    """Return a Probe for every node that accepted a TCP connection."""
    return asyncio.run(
        _run(nodes, concurrency, timeout, dns_concurrency, dns_timeout)
    )
