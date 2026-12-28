"""Auth session (AT-326) and audit broker (AT-310) settings, split out of config.py (200-line convention)."""

import logging
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

from app.core.config.constants import (
    DEFAULT_AUTH_SESSION_MAX_AGE,
    DEFAULT_CUSTOMER_SESSION_MAX_AGE,
    DEFAULT_REFRESH_REUSE_GRACE,
)

# config.py imports this module before its own load_dotenv() call runs.
load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent.parent.parent / ".env")


def _seconds_from_env(name: str, default: timedelta) -> timedelta:
    """Read a duration in whole seconds from the environment, falling back to ``default``."""
    return timedelta(seconds=int(os.getenv(name, str(int(default.total_seconds())))))


def _positive_seconds_from_env(name: str, default: timedelta) -> timedelta:
    """Like ``_seconds_from_env``, but a non-integer or ``<= 0`` value falls back to ``default``.

    A session cap of 0 or less would reject every refresh, i.e. silently log
    every user out after the access-token lifetime; a typo must not do that.
    """
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        seconds = int(raw)
    except ValueError:
        seconds = 0
    if seconds <= 0:
        logging.getLogger(__name__).warning(
            "Ignoring invalid %s=%r (whole seconds > 0 expected), using the default %s", name, raw, default
        )
        return default
    return timedelta(seconds=seconds)


class AuthSessionSettings:
    """Config mixin: absolute session lifetime and multi-tab refresh race tolerance.

    ``AUTH_SESSION_MAX_AGE`` caps a session measured from login (``auth_time``
    claim); rotation never extends it. ``AUTH_REFRESH_REUSE_GRACE`` is the window
    after a rotation in which a re-presented old token counts as a race between
    two tabs and does not revoke the session family. ``CUSTOMER_SESSION_MAX_AGE``
    is the same cap for customer-portal sessions (#996), kept separate so neither
    setting changes the other principal type. All: env var in seconds; an invalid
    or non-positive session cap is ignored with a warning (default applies).
    """

    AUTH_SESSION_MAX_AGE = _positive_seconds_from_env("AUTH_SESSION_MAX_AGE", DEFAULT_AUTH_SESSION_MAX_AGE)
    AUTH_REFRESH_REUSE_GRACE = _seconds_from_env("AUTH_REFRESH_REUSE_GRACE", DEFAULT_REFRESH_REUSE_GRACE)
    CUSTOMER_SESSION_MAX_AGE = _positive_seconds_from_env("CUSTOMER_SESSION_MAX_AGE", DEFAULT_CUSTOMER_SESSION_MAX_AGE)


class AuditBrokerSettings:
    """Config mixin: the AT-310 audit token broker (``/api/audit/*``).

    Off unless the test host sets ``AUDIT_BROKER_ENABLED=true``; the routes are
    then registered, and every request still needs the database marker
    ``tombola-test-environment``. Production never sets the variable.
    """

    AUDIT_BROKER_ENABLED = os.getenv("AUDIT_BROKER_ENABLED", "false").lower() == "true"
