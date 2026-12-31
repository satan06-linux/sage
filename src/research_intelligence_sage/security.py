"""Conservative URL validation for public-source retrieval.

Application-level validation is defence in depth, not a complete SSRF boundary.
Run network fetchers with infrastructure-level egress controls when exposed to users.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit, urlunsplit


class UnsafeURLError(ValueError):
    """Raised when a URL is not eligible for public web retrieval."""


def resolve_host_ips(hostname: str) -> set[str]:
    """Resolve a host and return all IP addresses provided by the resolver."""
    try:
        results = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise UnsafeURLError(f"Could not resolve host: {hostname}") from exc
    addresses = {item[4][0].split("%", 1)[0] for item in results}
    if not addresses:
        raise UnsafeURLError(f"Host resolved to no addresses: {hostname}")
    return addresses


def validate_public_http_url(url: str) -> str:
    """Validate and return a normalised public HTTP(S) URL.

    Rejects credentials, unsupported ports, localhost and non-global IPs. DNS results
    are checked before every request/redirect. Deployments still need egress firewalling
    to mitigate DNS rebinding and routing changes between validation and connection.
    """
    if not isinstance(url, str) or not url.strip():
        raise UnsafeURLError("URL must be a non-empty string")
    candidate = url.strip()
    try:
        parts = urlsplit(candidate)
        port = parts.port
    except ValueError as exc:
        raise UnsafeURLError("Malformed URL") from exc

    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"}:
        raise UnsafeURLError("Only HTTP and HTTPS URLs are supported")
    if not parts.hostname:
        raise UnsafeURLError("URL must include a hostname")
    if parts.username is not None or parts.password is not None:
        raise UnsafeURLError("URLs containing embedded credentials are not allowed")
    allowed_port = 443 if scheme == "https" else 80
    if port is not None and port != allowed_port:
        raise UnsafeURLError("Only the default HTTP/HTTPS ports are allowed")

    hostname = parts.hostname.rstrip(".").lower()
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".localhost"):
        raise UnsafeURLError("Localhost destinations are not allowed")

    try:
        literal = ipaddress.ip_address(hostname)
        addresses = {str(literal)}
    except ValueError:
        addresses = resolve_host_ips(hostname)

    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global:
            raise UnsafeURLError(f"Non-public destination address is not allowed: {ip}")

    # Drop fragments; they are client-side navigation and are not sent in HTTP requests.
    return urlunsplit((scheme, parts.netloc, parts.path or "/", parts.query, ""))
