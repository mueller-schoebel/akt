"""Trust X-Forwarded-For only from configured reverse proxies (AT-152 hardening).

Replaces the earlier unconditional ``ProxyFix`` that ran in every production
process. With that setup any peer could set ``X-Forwarded-For`` and choose its
own client IP, which made per-IP rate limits meaningless. Now the header is
honoured only when the socket peer (``REMOTE_ADDR``) is listed in
``TRUSTED_PROXIES``; every other request keeps its real socket address.

Per environment (see ``Docs/documentation/specs/platform/demo-org.md``):

- Production (Caddy, ``docker-compose.prod.yml``): set in the compose file to
  the private ``edge`` subnet that only Caddy and the backend share.
- Test (Nginx Proxy Manager, plain ``docker-compose.yml``): from the GitHub
  variable ``TRUSTED_PROXIES`` via ``Backend/.env``. It must be set there:
  the test container also runs in production mode.
- Unset in production mode: the app refuses to start (fail closed, F-10 in
  #1013). It used to fall back to a one-hop ``ProxyFix`` that let any peer
  set the header. Explicitly empty: nobody is trusted, with a startup warning.
- Development and tests: unset means nobody is trusted.
"""

import ipaddress
from collections.abc import Iterable
from typing import Any

from werkzeug.middleware.proxy_fix import ProxyFix

from app.core.config.constants import LOG_EVENT_TRUSTED_PROXIES_UNSET

Network = ipaddress.IPv4Network | ipaddress.IPv6Network

TRUSTED_PROXIES_UNSET_MESSAGE = (
    "TRUSTED_PROXIES is not set: refusing to start in production. Set it to the reverse proxy's "
    "IP/CIDR (production: docker-compose.prod.yml pins the Caddy edge subnet; test: GitHub variable "
    "TRUSTED_PROXIES). An explicitly empty value trusts no proxy."
)
TRUST_EVERYBODY_MESSAGE = (
    "TRUSTED_PROXIES entry {entry!r} has prefix length 0 and would trust X-Forwarded-For from every peer. "
    "List only the reverse proxy's IP/CIDR."
)


def parse_trusted_proxies(raw: str) -> list[Network]:
    """Parse a comma-separated list of IPs and CIDR networks.

    Args:
        raw: e.g. ``"172.20.0.5, 10.0.0.0/8"``. Empty or blank means no trust.

    Returns:
        Parsed networks (single addresses become /32 or /128).

    Raises:
        ValueError: If an entry is not a valid IP address or network, or is a
            prefix-length-0 network (``0.0.0.0/0``, ``::/0``) that would trust
            every peer. Raised at startup so a mistake fails loudly.
    """
    networks: list[Network] = []
    for entry in (part.strip() for part in raw.split(",")):
        if entry:
            network = ipaddress.ip_network(entry, strict=False)
            if network.prefixlen == 0:
                raise ValueError(TRUST_EVERYBODY_MESSAGE.format(entry=entry))
            networks.append(network)
    return networks


def _is_trusted(peer: str | None, networks: Iterable[Network]) -> bool:
    """Return whether the socket peer address falls inside any trusted network."""
    if not peer:
        return False
    try:
        address = ipaddress.ip_address(peer)
    except ValueError:
        return False
    return any(address in network for network in networks)


class TrustedProxyFix:
    """WSGI middleware: apply ``ProxyFix`` only when the socket peer is a trusted proxy."""

    def __init__(self, app: Any, trusted_proxies: str) -> None:
        """Wrap ``app``.

        Args:
            app: The WSGI application to wrap.
            trusted_proxies: Raw ``TRUSTED_PROXIES`` value (see :func:`parse_trusted_proxies`).
        """
        self.app = app
        self.networks = parse_trusted_proxies(trusted_proxies)
        self._proxy_fix = ProxyFix(app, x_for=1, x_proto=1, x_host=1)

    def __call__(self, environ, start_response):
        """Dispatch to the forwarded-header-aware app for trusted peers, else straight through."""
        if _is_trusted(environ.get("REMOTE_ADDR"), self.networks):
            return self._proxy_fix(environ, start_response)
        return self.app(environ, start_response)


def build_proxy_middleware(app: Any, trusted_proxies: str | None, production: bool, logger: Any) -> Any:
    """Wrap ``app`` according to ``TRUSTED_PROXIES`` and the environment.

    Args:
        app: The WSGI application to wrap.
        trusted_proxies: Raw ``TRUSTED_PROXIES``; None when the variable is not set at all.
        production: Whether the app runs with the production config.
        logger: Where the startup warning goes.

    Returns:
        The wrapped WSGI application.

    Raises:
        ValueError: In production when ``TRUSTED_PROXIES`` is not set at all.
    """
    if trusted_proxies is None and production:
        raise ValueError(TRUSTED_PROXIES_UNSET_MESSAGE)
    if production and not (trusted_proxies or "").strip():
        logger.warning(
            "TRUSTED_PROXIES is empty: X-Forwarded-For is ignored, behind a proxy every client shares its address.",
            extra={"event": LOG_EVENT_TRUSTED_PROXIES_UNSET, "outcome": "trust_nobody"},
        )
    return TrustedProxyFix(app, trusted_proxies or "")
