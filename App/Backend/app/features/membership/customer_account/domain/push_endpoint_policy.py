"""Which Web Push endpoint URLs the server is willing to POST to (#993, audit F-4).

A browser's `PushSubscription.endpoint` is supplied by the client, and the
server later POSTs to it from `push_sender`. Accepting any `https://` URL
would turn that into a blind server-side request to any host (SSRF). This
module narrows it to the real Web Push services:

- `validate_push_endpoint` — strict URL parsing plus a host allowlist; run
  when a subscription is captured and again right before each send (rows
  stored before this check existed may hold any host).
- The send-time DNS and redirect guards live in `push_send_guard`.

The default allowlist follows the vendors' documented push hosts: Chromium
(FCM), Firefox (Mozilla autopush), Safari (Apple: `*.push.apple.com`) and
Edge on Windows (WNS: only `notify.windows.com`). The comma-separated
`PUSH_ENDPOINT_ALLOWED_HOSTS` overrides it with hostnames (>= 2 labels) or
`*.<suffix>` (suffix >= 2 labels) matching subdomains only. No scheme, port,
path, IP or bare `*`. Empty means the default; an invalid value is logged
once and also falls back to the default — it never widens the list.
"""

import ipaddress
import logging
import os
import re
from typing import Any
from urllib.parse import urlsplit

from flask import current_app, has_app_context

from app.core.shared.exceptions import ValidationError

logger = logging.getLogger(__name__)

DEFAULT_ALLOWED_PUSH_HOSTS: tuple[str, ...] = (
    "fcm.googleapis.com",
    "updates.push.services.mozilla.com",
    "*.push.apple.com",
    "*.notify.windows.com",
)

_CONFIG_KEY = "PUSH_ENDPOINT_ALLOWED_HOSTS"
_WILDCARD_PREFIX = "*."
_ALLOWED_PORTS = (None, 443)
_LABEL = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
_reported_invalid: set[str] = set()


def _is_valid_hostname(name: str) -> bool:
    labels = name.split(".")
    return len(labels) >= 2 and all(_LABEL.match(x) for x in labels) and not _is_ip_literal(name)


def parse_allowed_hosts(raw: str) -> tuple[str, ...] | None:
    """Parse and validate a comma-separated allowlist value.

    Args:
        raw: The configured value.

    Returns:
        The normalized entries (empty tuple for a blank value), or None if
        any entry is invalid.
    """
    entries = tuple(e.strip().lower() for e in raw.split(",") if e.strip())
    for entry in entries:
        name = entry[len(_WILDCARD_PREFIX) :] if entry.startswith(_WILDCARD_PREFIX) else entry
        if not _is_valid_hostname(name):
            return None
    return entries


def allowed_push_hosts() -> tuple[str, ...]:
    """Return the effective host allowlist (app config first, then the env var).

    Returns:
        The configured entries (lower-cased); the default list if the value
        is blank, or invalid (logged once per distinct value).
    """
    configured = current_app.config.get(_CONFIG_KEY) if has_app_context() else None
    raw: Any = configured if configured is not None else os.getenv(_CONFIG_KEY, "")
    raw = raw if isinstance(raw, str) else ",".join(raw or ())
    parsed = parse_allowed_hosts(raw)
    if parsed is None:
        if raw not in _reported_invalid:
            _reported_invalid.add(raw)
            logger.error("Invalid %s, using the default push host allowlist", _CONFIG_KEY)
        return DEFAULT_ALLOWED_PUSH_HOSTS
    return parsed or DEFAULT_ALLOWED_PUSH_HOSTS


def log_effective_push_hosts() -> None:
    """Log the allowlist in force (called once when the push scheduler starts)."""
    logger.info("Push endpoint host allowlist: %s", ", ".join(allowed_push_hosts()))


def is_host_allowed(host: str, allowed: tuple[str, ...]) -> bool:
    """Check one already-normalized host against the allowlist.

    Args:
        host: Lower-case hostname without port or trailing dot.
        allowed: Exact hosts, or `*.suffix` entries for subdomains.

    Returns:
        Whether the host matches an entry on a dot boundary.
    """
    for entry in allowed:
        if entry.startswith(_WILDCARD_PREFIX):
            suffix = entry[len(_WILDCARD_PREFIX) :]
            if suffix and host.endswith("." + suffix):
                return True
        elif host == entry:
            return True
    return False


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return True


def push_endpoint_host(endpoint: str) -> str | None:
    """Parse an endpoint strictly and return its normalized host.

    Rejected (returns None): anything but `https`, credentials/userinfo,
    a port other than the default, IP literals, whitespace, control
    characters or backslashes anywhere in the URL (they invite parser
    differentials between this check and the HTTP client), and hosts with
    a trailing dot.

    Args:
        endpoint: The raw endpoint URL.

    Returns:
        The lower-cased hostname, or None if the URL is not acceptable.
    """
    if any(ch.isspace() or ord(ch) < 0x21 or ord(ch) > 0x7E or ch == "\\" for ch in endpoint):
        return None
    try:
        parts = urlsplit(endpoint)
        port = parts.port
    except ValueError:
        return None
    host = parts.hostname
    if (
        parts.scheme != "https"
        or "@" in parts.netloc
        or parts.username is not None
        or parts.password is not None
        or port not in _ALLOWED_PORTS
        or not host
        or host.endswith(".")
        or _is_ip_literal(host)
    ):
        return None
    return host.lower()


def is_push_endpoint_allowed(endpoint: str) -> bool:
    """Check an endpoint's syntax and host against the allowlist.

    Args:
        endpoint: The raw endpoint URL.

    Returns:
        Whether the server may send to this endpoint.
    """
    host = push_endpoint_host(endpoint)
    return host is not None and is_host_allowed(host, allowed_push_hosts())


def validate_push_endpoint(endpoint: str) -> None:
    """Raise unless the endpoint points at an allowed Web Push service.

    Args:
        endpoint: The raw endpoint URL.

    Raises:
        ValidationError: If the URL fails strict parsing or its host isn't
            on the allowlist (`error_code="push.endpoint_not_allowed"`).
    """
    if not is_push_endpoint_allowed(endpoint):
        raise ValidationError(
            "endpoint is not a supported Web Push service URL",
            error_code="push.endpoint_not_allowed",
        )
