"""Request guard for broker-issued audit tokens on every route (AT-310 review findings 1 and 2).

Registered on every app, whether or not the broker is enabled. Only requests
whose access token (header or cookie) carries ``audit: true`` are affected:

- **Credential and principal changes are refused** for every persona:
  profile changes (password/e-mail), creating, editing, deleting or
  resetting users, changing user permissions, creating organizations.
  An audit token can therefore never mint a password-based login.
- **Super-admin audit tokens are read-only outside the audit orgs**: a
  write is allowed only on a route whose ``organization_id`` is one of the
  organizations ``provision`` created. Platform settings, org creation,
  ClamAV and other global writes are refused.

Refusals answer 403 ``audit.action_forbidden`` and log ``audit.action_forbidden``.
Safe methods (GET/HEAD/OPTIONS) pass through; the token itself is still fully
verified (signature, expiry, revocation) by the route.
"""

import re

from flask import Flask, current_app, jsonify, request
from flask_jwt_extended import decode_token, get_jwt, verify_jwt_in_request

from app.core.config.constants import LOG_EVENT_AUDIT_ACTION_FORBIDDEN
from app.core.shared.utils.errors import build_error_body
from app.features.audit_broker.domain.audit_store import audit_org_ids
from app.features.membership.auth.domain.token_issuance import is_audit_token_claims

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
# Flask-RESTX endpoint names of routes that set credentials or create principals.
CREDENTIAL_ENDPOINTS = frozenset(
    {
        "auth_profile",
        "auth_users_list",
        "auth_user_detail",
        "auth_user_permissions",
        "auth_user_reset_password",
        "auth_register",
        "organizations_organization_list",
        # A push subscription outlives the audit window (re-review finding 3).
        "customer-account-push_push_subscribe",
    }
)
# Harmless global writes a super-admin audit token may still do.
SUPER_ADMIN_GLOBAL_WRITES = frozenset({"auth_logout"})


def _raw_tokens() -> list[str]:
    """Return every token-like value the request carries (header fields and access cookie).

    Deliberately broader than flask-jwt-extended's own parsing: it is only used
    to recognise an audit token whose verification failed, so it may over-match.
    """
    tokens: list[str] = []
    header = request.headers.get(current_app.config["JWT_HEADER_NAME"], "")
    for field in re.split(r",", header):
        tokens.extend(field.split())
    cookie = request.cookies.get(current_app.config["JWT_ACCESS_COOKIE_NAME"])
    if cookie:
        tokens.append(cookie)
    return tokens


def _is_audit_token(raw: str) -> bool:
    try:
        return is_audit_token_claims(decode_token(raw, allow_expired=True))
    except Exception:  # noqa: BLE001 - not a token of ours
        return False


def _looks_like_audit_token() -> bool:
    return any(_is_audit_token(raw) for raw in _raw_tokens())


def _audit_claims() -> dict | None:
    """Return the claims of an audit access token, or None for any other request.

    Uses the same extraction as the routes (``verify_jwt_in_request``: every
    header variant flask-jwt-extended accepts, and the access cookie with its
    CSRF check), so the guard sees exactly the token a route would accept
    (AT-310 re-review finding 1).

    Raises:
        Exception: The verification error, re-raised for a request that
            carries an audit token which failed verification (fail closed:
            the JWT error handlers answer it as for any route).
    """
    try:
        verify_jwt_in_request(optional=True)
    except Exception:
        if _looks_like_audit_token():
            raise
        return None  # not an audit token; the route itself rejects invalid tokens
    claims = get_jwt()
    return claims if is_audit_token_claims(claims) else None


def _is_super_admin(claims: dict) -> bool:
    return "organization_id" not in claims and claims.get("principal_type") != "customer_account"


def _forbid(error_code: str):
    current_app.logger.warning(
        "Audit token used for a forbidden action",
        extra={"event": LOG_EVENT_AUDIT_ACTION_FORBIDDEN, "endpoint": request.endpoint, "path": request.path},
    )
    message = "Not allowed with an audit token"
    body, code = build_error_body({"error": message, "message": message, "error_code": error_code}, 403)
    return jsonify(body), code


def guard_audit_token():
    """``before_request`` hook; returns a 403 response for a forbidden audit-token request."""
    if request.method in SAFE_METHODS:
        return None
    claims = _audit_claims()
    if claims is None:
        return None
    if request.endpoint in CREDENTIAL_ENDPOINTS:
        return _forbid(error_code="audit.action_forbidden")
    if _is_super_admin(claims) and request.endpoint not in SUPER_ADMIN_GLOBAL_WRITES:
        org_id = (request.view_args or {}).get("organization_id")
        if org_id is None or str(org_id) not in audit_org_ids():
            return _forbid(error_code="audit.action_forbidden")
    return None


def register_audit_token_guard(app: Flask) -> None:
    """Install :func:`guard_audit_token` on ``app``."""
    app.before_request(guard_audit_token)
