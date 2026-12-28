"""Audit token broker endpoints ``/api/audit/token`` and ``/api/audit/revoke`` (AT-310).

A plain Flask blueprint (not a Flask-RESTX namespace), so it is registered
per app and only when ``AUDIT_BROKER_ENABLED`` is set: production never even
has the routes. Every request additionally requires, in this order:

1. the database marker ``tombola-test-environment`` (else 404),
2. the broker key in ``X-Audit-Broker-Key`` (else 401; well-formed wrong keys
   are counted per IP and revoke all audit tokens at the limit),
3. for ``/token``: an open audit window (else 403), and for the
   ``super-admin`` persona a window opened with ``--allow-super-admin``.

Every refusal is logged as ``audit.access_denied`` with a ``reason`` field
(the alert hook); nothing secret is ever logged or returned except the
access token itself. The request guard for audit tokens on all other
routes lives in :mod:`audit_token_guard` and is registered unconditionally.
"""

from flask import Blueprint, Flask, current_app, jsonify, request
from flask_limiter.util import get_remote_address

from app import db, limiter
from app.core.cli import env_accounts_guard
from app.core.config.constants import (
    LOG_EVENT_AUDIT_ACCESS_DENIED,
    LOG_EVENT_AUDIT_BROKER_LOCKOUT,
    LOG_EVENT_AUDIT_TOKEN_ISSUED,
    LOG_EVENT_AUDIT_TOKENS_REVOKED,
)
from app.core.shared.exceptions import NotFoundError, PermissionError, ValidationError
from app.core.shared.utils.errors import build_error_body
from app.features.audit_broker.api.audit_token_guard import register_audit_token_guard
from app.features.audit_broker.domain import audit_window
from app.features.audit_broker.domain.audit_personas import KIND_SUPER_ADMIN, KIND_USER
from app.features.audit_broker.domain.audit_token_service import (
    issue_audit_token,
    resolve_persona,
)

BROKER_KEY_HEADER = "X-Audit-Broker-Key"

audit_broker_bp = Blueprint("audit_broker", __name__, url_prefix="/api/audit")


def register_audit_broker(app: Flask) -> None:
    """Always guard audit tokens; register the broker routes only if configured."""
    register_audit_token_guard(app)
    if app.config.get("AUDIT_BROKER_ENABLED"):
        app.register_blueprint(audit_broker_bp)


def _deny(status: int, error_code: str, message: str):
    """Log a refusal (alert hook) and build the JSON error response."""
    current_app.logger.warning(
        "Audit broker access denied",
        extra={"event": LOG_EVENT_AUDIT_ACCESS_DENIED, "reason": error_code, "path": request.path},
    )
    body, code = build_error_body({"error": message, "message": message, "error_code": error_code}, status)
    return jsonify(body), code


def _check_key():
    """Verify the broker key; count well-formed wrong keys per IP. Return an error response or None."""
    presented = request.headers.get(BROKER_KEY_HEADER)
    if audit_window.verify_broker_key(presented):
        return None
    # A missing or malformed header is refused without counting, so nobody
    # can trip the lockout without even trying a plausible key.
    if audit_window.is_well_formed_key(presented) and audit_window.register_failed_attempt(
        get_remote_address()
    ):
        current_app.logger.error(
            "Audit broker: too many wrong keys from one client, audit tokens revoked",
            extra={"event": LOG_EVENT_AUDIT_BROKER_LOCKOUT, "client_ip": get_remote_address()},
        )
    return _deny(401, error_code="audit.broker_key_invalid", message="Invalid broker key")


def _gate(require_window: bool):
    """Run the checks shared by both endpoints; return an error response or None."""
    if not current_app.config.get("AUDIT_BROKER_ENABLED"):
        return _deny(404, error_code="audit.broker_unavailable", message="Not found")
    _name, marker = env_accounts_guard.read_database_marker(db.session)
    if marker != env_accounts_guard.TEST_DB_MARKER:
        return _deny(404, error_code="audit.broker_unavailable", message="Not found")
    denied = _check_key()
    if denied is not None:
        return denied
    if require_window and not audit_window.is_window_open():
        return _deny(403, error_code="audit.window_closed", message="Audit window is closed")
    return None


@audit_broker_bp.post("/token")
@limiter.limit("30 per 15 minutes")
def issue_token():
    """Return a short-lived access token for one audit persona (no refresh token)."""
    denied = _gate(require_window=True)
    if denied is not None:
        return denied
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _deny(400, error_code="audit.persona_invalid", message="JSON object expected")
    try:
        persona, principal = resolve_persona(data.get("persona"), data.get("org_slug"))
    except ValidationError as exc:
        return _deny(400, error_code="audit.persona_invalid", message=str(exc))
    except NotFoundError as exc:
        return _deny(404, error_code="audit.account_not_provisioned", message=str(exc))
    if persona.kind == KIND_SUPER_ADMIN and not audit_window.super_admin_allowed():
        return _deny(403, error_code="audit.super_admin_not_allowed", message="Super admin not enabled")
    try:
        token, expires_in = issue_audit_token(
            principal, audit_window.current_family_id(), audit_window.window_remaining()
        )
    except PermissionError:
        return _deny(403, error_code="audit.window_closed", message="Audit window is closed")
    org_slug = data.get("org_slug") if persona.kind == KIND_USER else None
    current_app.logger.info(
        "Audit token issued",
        extra={"event": LOG_EVENT_AUDIT_TOKEN_ISSUED, "persona": persona.name, "org_slug": org_slug},
    )
    return jsonify(
        {
            "access_token": token,
            "token_type": "Bearer",  # nosec B105 - token type name, not a secret
            "expires_in": expires_in,
            "persona": persona.name,
            "org_slug": org_slug,
        }
    )


@audit_broker_bp.post("/revoke")
@limiter.limit("30 per 15 minutes")
def revoke_tokens():
    """Revoke every token the broker has issued (works with the window closed, too)."""
    denied = _gate(require_window=False)
    if denied is not None:
        return denied
    audit_window.revoke_audit_tokens()
    current_app.logger.info("Audit tokens revoked", extra={"event": LOG_EVENT_AUDIT_TOKENS_REVOKED})
    return jsonify({"revoked": True})
