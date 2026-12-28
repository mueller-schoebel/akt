"""Helpers for the HttpOnly refresh-token cookie (AT-285).

The refresh token is delivered to the browser exclusively as an HttpOnly,
SameSite cookie scoped to ``/api/auth`` (flags and lifetimes come from the
``JWT_*`` app config), accompanied by a JS-readable ``csrf_refresh_token``
cookie for the double-submit CSRF check. It never appears in a JSON body.
"""

from datetime import UTC, datetime, timedelta

from flask import Response, current_app, jsonify, make_response, request
from flask_jwt_extended import decode_token, set_refresh_cookies, unset_refresh_cookies
from flask_jwt_extended.exceptions import CSRFError, JWTExtendedException
from jwt.exceptions import PyJWTError

from app.core.shared.exceptions import AuthenticationError
from app.core.shared.utils.errors import build_error_body


def _refresh_cookie_max_age() -> int | None:
    """Cookie lifetime = refresh-token lifetime (flask-jwt-extended defaults to ~1 year otherwise)."""
    lifetime = current_app.config["JWT_REFRESH_TOKEN_EXPIRES"]
    if isinstance(lifetime, timedelta):
        return int(lifetime.total_seconds())
    return int(lifetime) if lifetime else None


def json_with_refresh_cookie(body: dict, status: int, refresh_token: str) -> Response:
    """Build a JSON response that also sets the refresh (+ CSRF) cookies.

    Args:
        body: JSON-serialisable response body (must not contain the refresh token).
        status: HTTP status code.
        refresh_token: The encoded refresh JWT to place in the cookie.

    Returns:
        Response: The response carrying ``Set-Cookie`` headers.
    """
    response = make_response(jsonify(body), status)
    set_refresh_cookies(response, refresh_token, max_age=_refresh_cookie_max_age())
    return response


def json_clearing_refresh_cookie(body: dict, status: int = 200) -> Response:
    """Build a JSON response that deletes the refresh (+ CSRF) cookies."""
    response = make_response(jsonify(body), status)
    unset_refresh_cookies(response)
    return response


def error_clearing_refresh_cookie(message: str, error_code: str, status: int = 401) -> Response:
    """Build a JSON error response (standard error body) that also deletes the refresh (+ CSRF) cookies.

    Used when the cookies are known to be dead or the session is being ended, so
    the browser stops sending (and the SPA stops retrying) a doomed credential.
    """
    body, _ = build_error_body({"error": message, "message": message, "error_code": error_code}, status)
    return json_clearing_refresh_cookie(body, status)


def error_keeping_cookies(message: str, error_code: str, status: int = 401):
    """Build the standard error body *without* touching the cookies.

    Used when a rotation race was lost: the winning request has just set a valid
    successor cookie, and a delete-cookie header here could wipe it (AT-326).
    """
    body, _ = build_error_body({"error": message, "message": message, "error_code": error_code}, status)
    return body, status


def decode_refresh_cookie_for_logout() -> dict | None:
    """Decode the refresh cookie for logout, always enforcing the CSRF double-submit.

    Logout cannot use ``@jwt_required(refresh=True)``: it must also work when
    the cookie is already expired/invalid (the client still wants the cookie
    gone), while a *valid* cookie must still be CSRF-checked so a cross-site
    page cannot log the user out. The SPA always sends the header, so a valid
    ``Authorization`` header does not waive it.

    Returns:
        dict | None: The refresh token's claims, or None when there is no cookie
        or it is expired/invalid (nothing to revoke).

    Raises:
        AuthenticationError: If a cookie is present but the ``X-CSRF-TOKEN``
            header is missing or does not match (``auth.csrf_invalid``).
    """
    encoded = request.cookies.get(current_app.config["JWT_REFRESH_COOKIE_NAME"])
    if not encoded:
        return None
    csrf_value = request.headers.get(current_app.config["JWT_REFRESH_CSRF_HEADER_NAME"])
    if not csrf_value:
        raise AuthenticationError("Missing CSRF token", error_code="auth.csrf_invalid")
    try:
        claims = decode_token(encoded, csrf_value=csrf_value)
    except CSRFError as exc:
        raise AuthenticationError("CSRF token mismatch", error_code="auth.csrf_invalid") from exc
    except (JWTExtendedException, PyJWTError):
        return None
    return claims if claims.get("type") == "refresh" else None


def expires_at(claims: dict) -> datetime:
    """Return a token's ``exp`` claim as an aware UTC datetime."""
    return datetime.fromtimestamp(claims["exp"], tz=UTC)
