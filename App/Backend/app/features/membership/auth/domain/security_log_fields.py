"""Shared fields and a safe emitter for security log events (#1069).

Every security event names its principal with the same three values as the
Prometheus label ``tombola_login_attempts_total{principal_type}``:
``user``, ``super_admin`` and ``customer_account``. The client IP is always
``request.remote_addr``: the socket peer, or the ``X-Forwarded-For`` address
only when the peer is a trusted proxy (``core/shared/utils/trusted_proxy.py``).
The raw header is never read here, and a value that is not an IP address
(e.g. a forged header passed on by a misconfigured proxy) is dropped.
Organization slugs come from the request (body or URL) and are logged only
through ``safe_slug``, an allowlist that drops anything else (#1076).

Security events are written on request paths whose response must not depend
on logging: ``emit_safely`` turns any failure while building or writing an
event into one ``logger.exception`` line and never raises.
"""

import contextlib
import ipaddress
import re
from collections.abc import Callable

from flask import current_app, has_request_context, request

PRINCIPAL_USER = "user"
PRINCIPAL_SUPER_ADMIN = "super_admin"
PRINCIPAL_CUSTOMER_ACCOUNT = "customer_account"
_SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,199}")


def principal_type_of(claims: dict) -> str:
    """Return the principal type of verified JWT ``claims``.

    Args:
        claims: Verified claims of an access or refresh token.

    Returns:
        str: ``customer_account``, ``user`` (has ``organization_id``) or ``super_admin``.
    """
    if claims.get("principal_type") == PRINCIPAL_CUSTOMER_ACCOUNT:
        return PRINCIPAL_CUSTOMER_ACCOUNT
    if "organization_id" in claims:
        return PRINCIPAL_USER
    return PRINCIPAL_SUPER_ADMIN


def client_ip() -> str | None:
    """Return the resolved client IP of the current request, or None.

    Returns:
        str | None: ``request.remote_addr`` after the trusted-proxy resolution,
            normalised; None outside a request or if it is not an IP address.
    """
    if not has_request_context() or not request.remote_addr:
        return None
    try:
        return str(ipaddress.ip_address(request.remote_addr))
    except ValueError:
        return None


def safe_slug(value: object) -> str | None:
    """Return ``value`` if it is slug-shaped, else None (never log attacker text, #1076).

    Args:
        value: An organization slug taken from the request.

    Returns:
        str | None: The slug if it matches ``[A-Za-z0-9][A-Za-z0-9_-]{0,199}``, otherwise None.
    """
    if isinstance(value, str) and _SLUG.fullmatch(value):
        return value
    return None


def emit_safely(emit: Callable[[], None], event: str) -> None:
    """Run ``emit`` (build and write one security event); never let it raise.

    Args:
        emit: Builds the event fields and writes the log line.
        event: The event name, for the fallback line if ``emit`` fails.
    """
    try:
        emit()
    except Exception:  # noqa: BLE001 - logging must never change the response
        # Last resort: if the logger itself is broken, drop the line rather than the response.
        with contextlib.suppress(Exception):
            current_app.logger.exception("Security event could not be logged", extra={"failed_event": event})
