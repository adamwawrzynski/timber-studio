"""SSRF guard: decides whether a URL may be fetched, before any connection (REFERENCES-002)."""

import ipaddress
import socket
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

Resolver = Callable[[str, int], list[str]]

_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal")
_NAT64 = ipaddress.ip_network("64:ff9b::/96")


class BlockedUrl(Exception):
    """The link may not be fetched; the message is shown to the user."""


@dataclass(frozen=True)
class CheckedUrl:
    url: str
    scheme: str
    host: str
    port: int
    addresses: list[str]


def system_resolver(host: str, port: int) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        return []
    return list(dict.fromkeys(str(info[4][0]) for info in infos))


def _literal(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        pass
    try:  # decimal, hex and octal forms such as 2130706433, 0x7f.1, 0177.0.0.1
        return ipaddress.IPv4Address(socket.inet_aton(host))
    except OSError:
        return None


def _is_public(addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(addr, ipaddress.IPv6Address):
        embedded = addr.ipv4_mapped or addr.sixtofour
        if embedded is not None:
            return _is_public(embedded)
        if addr in _NAT64:
            return False
    return addr.is_global and not addr.is_multicast


def check_url(url: str, resolver: Resolver = system_resolver) -> CheckedUrl:
    if not url or any(ch.isspace() or ord(ch) < 32 for ch in url):
        raise BlockedUrl("This is not a valid link.")
    try:
        parts = urlsplit(url)
        port = parts.port
        host = (parts.hostname or "").rstrip(".").lower()
    except ValueError:
        raise BlockedUrl("This is not a valid link.") from None
    if parts.scheme not in ("http", "https"):
        raise BlockedUrl("Only http and https links can be fetched.")
    if not host:
        raise BlockedUrl("This link has no host name.")
    if parts.username is not None or parts.password is not None:
        raise BlockedUrl("Links with a user name or password are not allowed.")
    default = 443 if parts.scheme == "https" else 80
    if port not in (None, 80, 443):
        raise BlockedUrl("Only the standard web ports 80 and 443 are allowed.")
    port = port or default
    if host == "localhost" or host.endswith(_BLOCKED_SUFFIXES):
        raise BlockedUrl("Links to this computer or a local network are not allowed.")
    literal = _literal(host)
    addresses = [str(literal)] if literal is not None else resolver(host, port)
    if not addresses:
        raise BlockedUrl("This host name could not be resolved.")
    for text in addresses:
        if not _is_public(ipaddress.ip_address(text)):
            raise BlockedUrl(
                "This link points to a private or local network address, which is not allowed."
            )
    return CheckedUrl(url, parts.scheme, host, port, addresses)
