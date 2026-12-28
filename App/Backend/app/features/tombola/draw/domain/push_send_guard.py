"""Send-time SSRF guards for Web Push delivery (#993, audit F-4).

Defence in depth behind the subscribe-time host allowlist
(`push_endpoint_policy`):

- `check_push_host` resolves the endpoint host and refuses it if *any*
  A/AAAA record is not publicly routable (private, loopback, link-local
  incl. 169.254.169.254, shared, reserved, multicast; IPv4-mapped and
  NAT64-embedded addresses are judged by their IPv4 part). DNS errors are
  reported separately from such policy violations. Results are cached per
  host for a short window so one notification run resolves each push
  service once, and each lookup is bounded by a timeout so a hung resolver
  can't stall the fan-out.
- `NoRedirectSession` never follows redirects and ignores proxy settings
  from the environment.

Residual risk: this is a check, not an IP pin. The HTTP client resolves the
host again when it connects, so a DNS answer that changes in between (DNS
rebinding) is not caught here. The allowlist already restricts hosts to the
push vendors' own DNS zones, which is what keeps that risk small.
"""

import ipaddress
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from enum import Enum
from typing import Any

import requests

_LOOKUP_TIMEOUT_SECONDS = 3.0
_CACHE_TTL_SECONDS = 300.0
_NAT64_WELL_KNOWN = ipaddress.ip_network("64:ff9b::/96")
_NAT64_LOCAL_USE = ipaddress.ip_network("64:ff9b:1::/48")
# A small, long-lived pool: a lookup that outlives its timeout keeps its
# worker busy until the OS resolver gives up, but never blocks the caller.
_resolver_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="push-dns")
_cache: dict[str, tuple[float, "HostCheck"]] = {}


class HostCheck(Enum):
    """Outcome of a send-time host check."""

    PUBLIC = "public"
    NON_PUBLIC = "non_public"
    LOOKUP_FAILED = "lookup_failed"


def is_public_ip(address: str) -> bool:
    """Check whether one resolved address is publicly routable unicast.

    Args:
        address: An IPv4/IPv6 address string (an IPv6 zone suffix is ignored).

    Returns:
        False for anything not globally routable, multicast, NAT64
        local-use, or unparsable; IPv4-mapped and well-known-prefix NAT64
        addresses are judged by their embedded IPv4 address.
    """
    try:
        ip: Any = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        if ip in _NAT64_LOCAL_USE:
            return False
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        elif ip in _NAT64_WELL_KNOWN:
            ip = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    return bool(ip.is_global) and not ip.is_multicast


def _resolve(host: str) -> HostCheck:
    future = _resolver_pool.submit(socket.getaddrinfo, host, 443, proto=socket.IPPROTO_TCP)
    try:
        infos = future.result(timeout=_LOOKUP_TIMEOUT_SECONDS)
    except (OSError, UnicodeError, FutureTimeoutError):
        return HostCheck.LOOKUP_FAILED
    addresses = {str(info[4][0]) for info in infos or ()}
    if not addresses:
        return HostCheck.LOOKUP_FAILED
    return HostCheck.PUBLIC if all(is_public_ip(a) for a in addresses) else HostCheck.NON_PUBLIC


def check_push_host(host: str) -> HostCheck:
    """Resolve a push host (cached, time-bounded) and classify the answer.

    Args:
        host: The already allowlisted, normalized hostname.

    Returns:
        PUBLIC if every record is public, NON_PUBLIC if any is not, and
        LOOKUP_FAILED for DNS errors, empty answers or a timeout (never
        cached, so the next device retries).
    """
    now = time.monotonic()
    cached = _cache.get(host)
    if cached is not None and cached[0] > now:
        return cached[1]
    result = _resolve(host)
    if result is not HostCheck.LOOKUP_FAILED:
        _cache[host] = (now + _CACHE_TTL_SECONDS, result)
    return result


def clear_host_cache() -> None:
    """Forget cached host checks (tests)."""
    _cache.clear()


class NoRedirectSession(requests.Session):
    """A `requests.Session` that never follows redirects or env proxy settings.

    `trust_env = False`: HTTP(S)_PROXY, NO_PROXY and .netrc from the
    process environment are ignored, so the POST goes straight to the
    checked host rather than through whatever proxy the environment names.
    """

    def __init__(self) -> None:
        """Create the session with environment settings disabled."""
        super().__init__()
        self.trust_env = False

    def request(self, *args: Any, **kwargs: Any) -> requests.Response:  # type: ignore[override]
        """Send a request with `allow_redirects` forced to False.

        Args:
            *args: Passed through to `requests.Session.request`.
            **kwargs: Passed through; `allow_redirects` is always False.

        Returns:
            The (possibly 3xx) response, unfollowed.
        """
        kwargs["allow_redirects"] = False
        return super().request(*args, **kwargs)
