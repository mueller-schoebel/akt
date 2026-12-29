"""Audit window, broker key and token family of the audit broker (AT-310).

State lives in ``app_settings`` (see :mod:`audit_store`).

- **Window**: ``audit_broker.window_until`` (ISO UTC), open while in the future.
  ``audit_broker.allow_super_admin`` says whether the super-admin persona may
  be issued in this window (``enable --allow-super-admin``).
- **Broker key**: only its SHA-256 hex digest is stored. Keys must have the
  ``secrets.token_urlsafe(32)`` shape (>= 43 URL-safe characters, 256 bits),
  so a fast hash is enough.
- **Token family**: every broker token carries ``fid`` = the current family;
  revoking writes the AT-326 family marker and starts a new family.
- **Wrong keys**: counted per client IP (stored only as a keyed hash), atomically, only for well-formed
  keys (a missing or malformed header cannot trip anything). At
  :data:`MAX_FAILED_KEY_ATTEMPTS` per IP all audit tokens are revoked and an
  alert is logged; the window stays as it is.
"""

import hashlib
import hmac
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from flask import current_app

from app import db
from app.core.shared.exceptions import ValidationError
from app.features.audit_broker.domain import audit_store as store
from app.features.membership.auth.domain.token_family import revoke_family
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)

KEY_HASH = "audit_broker.key_sha256"
WINDOW_UNTIL = "audit_broker.window_until"
ALLOW_SUPER_ADMIN = "audit_broker.allow_super_admin"
FAMILY_ID = "audit_broker.family_id"
FAILED_PREFIX = "audit_broker.failed:"

MAX_WINDOW_MINUTES = 24 * 60
MAX_FAILED_KEY_ATTEMPTS = 10
AUDIT_TOKEN_LIFETIME = timedelta(minutes=15)
BROKER_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{43,128}$")


def _now(now: datetime | None) -> datetime:
    return now if now is not None else datetime.now(UTC)


def window_until() -> datetime | None:
    """Return when the audit window closes, or None if it is closed/never opened."""
    raw = store.get_value(WINDOW_UNTIL)
    return datetime.fromisoformat(raw) if raw else None


def is_window_open(now: datetime | None = None) -> bool:
    """Return True while the audit window is open."""
    until = window_until()
    return until is not None and _now(now) < until


def window_remaining(now: datetime | None = None) -> timedelta:
    """Return the time left in the window (zero or negative when closed)."""
    until = window_until()
    return until - _now(now) if until is not None else timedelta(0)


def super_admin_allowed() -> bool:
    """Return True if the current window was opened with ``--allow-super-admin``."""
    return store.get_value(ALLOW_SUPER_ADMIN) == "true" and is_window_open()


def current_family_id() -> str:
    """Return the token family of the current window, creating one if missing."""
    family_id = store.get_value(FAMILY_ID)
    if family_id is None:
        family_id = str(uuid.uuid4())
        store.set_value(FAMILY_ID, family_id)
        db.session.commit()
    return family_id


def revoke_audit_tokens() -> None:
    """Revoke every broker-issued token (current family) and start a new family.

    Also deletes the audit customer's push subscriptions: they would outlive
    the window (AT-310 re-review finding 3; the guard refuses new ones).
    """
    family_id = store.get_value(FAMILY_ID)
    if family_id is not None:
        # revoke_family commits; a marker outliving every audit token is enough.
        revoke_family(family_id, datetime.now(UTC) + AUDIT_TOKEN_LIFETIME + timedelta(minutes=5))
    store.set_value(FAMILY_ID, str(uuid.uuid4()))
    customer_id = store.get_value(store.CUSTOMER_ID)
    if customer_id is not None:
        PushSubscription.query.filter_by(customer_account_id=uuid.UUID(customer_id)).delete(
            synchronize_session=False
        )
    db.session.commit()


def open_window(minutes: int, allow_super_admin: bool = False, now: datetime | None = None) -> datetime:
    """Open (or re-open) the audit window for ``minutes``; old tokens are revoked.

    Raises:
        ValidationError: If ``minutes`` is outside 1..MAX_WINDOW_MINUTES.
    """
    if not 1 <= minutes <= MAX_WINDOW_MINUTES:
        raise ValidationError(
            f"Window must be 1..{MAX_WINDOW_MINUTES} minutes", error_code="audit.window_invalid"
        )
    revoke_audit_tokens()
    until = _now(now) + timedelta(minutes=minutes)
    store.set_value(WINDOW_UNTIL, until.isoformat())
    store.set_value(ALLOW_SUPER_ADMIN, "true" if allow_super_admin else None)
    store.delete_prefix(FAILED_PREFIX)
    db.session.commit()
    return until


def close_window() -> None:
    """Close the audit window and revoke every broker-issued token."""
    store.set_value(WINDOW_UNTIL, None)
    store.set_value(ALLOW_SUPER_ADMIN, None)
    db.session.commit()
    revoke_audit_tokens()


def _digest(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def is_well_formed_key(key: str | None) -> bool:
    """Return True if ``key`` has the shape of a broker key (says nothing about validity)."""
    return bool(key) and BROKER_KEY_RE.fullmatch(key or "") is not None


def install_broker_key(key: str) -> None:
    """Store the hash of ``key`` as the broker key (replacing any old one).

    Raises:
        ValidationError: If the key is not a ``token_urlsafe(32)``-shaped string.
    """
    if not is_well_formed_key(key):
        raise ValidationError(
            "Broker key must be 43-128 URL-safe characters (secrets.token_urlsafe(32))",
            error_code="audit.broker_key_format",
        )
    store.set_value(KEY_HASH, _digest(key))
    store.delete_prefix(FAILED_PREFIX)
    db.session.commit()


def generate_broker_key() -> str:
    """Create, install and return a new random broker key (the only time it is visible)."""
    key = secrets.token_urlsafe(32)
    install_broker_key(key)
    return key


def verify_broker_key(presented: str | None) -> bool:
    """Return True if ``presented`` matches the installed broker key (constant time)."""
    stored = store.get_value(KEY_HASH)
    if not stored or not presented:
        return False
    return hmac.compare_digest(stored, _digest(presented))


def _failed_key(client_ip: str | None) -> str:
    """Return the counter key of ``client_ip``: a keyed hash, because counters do not expire."""
    secret = str(current_app.config["JWT_SECRET_KEY"]).encode()
    digest = hmac.new(secret, f"audit-broker-ip:{client_ip}".encode(), hashlib.sha256).hexdigest()
    return FAILED_PREFIX + digest


def register_failed_attempt(client_ip: str | None) -> bool:
    """Count a well-formed wrong key for ``client_ip``; at the limit revoke all audit tokens.

    Counts with the window open or closed. Returns True when the IP is at or
    over the limit (lockout: the caller logs the alert).
    """
    attempts = store.increment(_failed_key(client_ip))
    if attempts >= MAX_FAILED_KEY_ATTEMPTS:
        revoke_audit_tokens()
        return True
    return False


def failed_attempts() -> int:
    """Return the number of wrong broker keys (all IPs) since the last enable/key change."""
    return store.sum_prefix(FAILED_PREFIX)
