"""Validate DNS answers and pin the connection; never follow redirects."""
import asyncio
import ipaddress
import socket
import threading
from urllib.parse import urlsplit, urlunsplit
import httpx
from app.core.config import settings

_dns_slots = threading.BoundedSemaphore(8)
_translation_networks = [ipaddress.ip_network("64:ff9b::/96"), ipaddress.ip_network("64:ff9b:1::/48")]


def resolve_target(raw_url: str):
    parsed = urlsplit(raw_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("Only HTTP/HTTPS URLs without credentials or fragments are supported")
    host = parsed.hostname.rstrip(".").lower()
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    local = (settings.environment == "development" and settings.allow_local_monitoring
             and not settings.public_demo and host in {"localhost", "127.0.0.1", "::1"}
             and port == 8001 and parsed.path in {"", "/", "/health"} and not parsed.query)
    if settings.public_demo and (not settings.demo_live_url or raw_url != settings.demo_live_url):
        raise ValueError("Arbitrary monitoring is disabled in public demo mode")
    allowed = {h.strip().lower() for h in settings.monitor_allowed_hosts.split(",") if h.strip()}
    if not local and (port not in {80, 443} or host not in allowed):
        raise ValueError("Monitoring requires an explicitly approved host and port 80 or 443")
    if not _dns_slots.acquire(blocking=False):
        raise ValueError("DNS resolution capacity reached")
    try:
        try:
            records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except socket.gaierror:
            raise ValueError("Hostname could not be resolved") from None
    finally:
        _dns_slots.release()
    addresses = [ipaddress.ip_address(r[4][0].split("%")[0]) for r in records]
    if not addresses:
        raise ValueError("Hostname did not resolve")
    for address in addresses:
        if local and address.is_loopback:
            continue
        if (not address.is_global or address.is_multicast or address.is_reserved
                or any(address in network for network in _translation_networks)
                or getattr(address, "ipv4_mapped", None) or getattr(address, "sixtofour", None)
                or getattr(address, "teredo", None)):
            raise ValueError("Private, local, reserved and metadata addresses cannot be monitored")
    address = str(addresses[0])
    netloc = f"[{address}]" if ":" in address else address
    pinned = urlunsplit((parsed.scheme, f"{netloc}:{port}", parsed.path or "/", parsed.query, ""))
    authority = f"[{host}]" if ":" in host else host
    if port != (443 if parsed.scheme == "https" else 80):
        authority += f":{port}"
    return pinned, authority, host


def validate_monitor_url(raw_url: str) -> str:
    resolve_target(raw_url)
    return raw_url


async def fetch_status(raw_url: str) -> int:
    async with asyncio.timeout(settings.monitor_timeout_seconds):
        pinned, authority, host = await asyncio.to_thread(resolve_target, raw_url)
        async with httpx.AsyncClient(timeout=settings.monitor_timeout_seconds, follow_redirects=False,
                                     trust_env=False, limits=httpx.Limits(max_connections=1)) as client:
            async with client.stream("GET", pinned, headers={"Host": authority, "Accept-Encoding": "identity"},
                                     extensions={"sni_hostname": host}) as response:
                size = 0
                async for chunk in response.aiter_raw(chunk_size=4096):
                    size += len(chunk)
                    if size > settings.monitor_max_response_bytes:
                        raise ValueError("Health response exceeded the size limit")
                return response.status_code
