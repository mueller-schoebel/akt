"""Rate-limit key that identifies one client by its network address."""

import ipaddress

from flask import request

# Providers hand out at least a /64 per connection, so it counts as one client.
IPV6_CLIENT_PREFIX = 64


def client_rate_limit_key() -> str:
    """Return the rate-limit key of the calling client.

    IPv4 (also IPv4-mapped IPv6) counts per address, IPv6 per /64 network.
    ``request.remote_addr`` already honours ``TRUSTED_PROXIES``.

    Returns:
        A key that is never empty, because Flask-Limiter skips a limit without
        one. Requests without a valid address share the key ``unknown``.
    """
    try:
        address = ipaddress.ip_address(request.remote_addr or "")
    except ValueError:
        return "unknown"
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped is None:
            return str(ipaddress.ip_network((int(address), IPV6_CLIENT_PREFIX), strict=False))
        address = address.ipv4_mapped
    return str(address)
