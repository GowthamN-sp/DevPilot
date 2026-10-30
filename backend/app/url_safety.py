import ipaddress
import socket
from urllib.parse import urlparse

DEMO_ALLOWED = {
    ("127.0.0.1", 8001),
    ("localhost", 8001),
}

def validate_monitor_url(raw_url: str) -> str:
    parsed = urlparse(raw_url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Only valid http:// or https:// URLs are supported")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing embedded credentials are not allowed")
    host = parsed.hostname.rstrip(".").lower()
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    if host in ("localhost", "127.0.0.1", "::1"):
        if (host, port) not in DEMO_ALLOWED or parsed.path not in ("/", "/health"):
            raise ValueError("Loopback monitoring is restricted to the bundled demo service on port 8001")
        return raw_url
    if port not in (80, 443):
        raise ValueError("Only standard HTTP/HTTPS ports are allowed for remote monitoring")
    try:
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError("Hostname could not be resolved") from exc
    if not records:
        raise ValueError("Hostname did not resolve")
    for record in records:
        ip = ipaddress.ip_address(record[4][0].split("%")[0])
        if not ip.is_global:
            raise ValueError("Private, local, reserved and link-local addresses cannot be monitored")
    return raw_url
