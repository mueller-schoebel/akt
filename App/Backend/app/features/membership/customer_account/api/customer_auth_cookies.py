"""HttpOnly refresh cookie of the customer-portal session (#996).

The customer PWA and the admin app share one origin, and flask-jwt-extended's
``JWT_*`` cookie settings are global (admin app). So the customer cookies have
their own names and path and are set and checked here by hand, never via
``set_refresh_cookies``/``@jwt_required(locations=["cookies"])``:

- ``customer_refresh_token``: HttpOnly, ``Path=/api/public/customer-portal/account/session``.
- ``customer_csrf_refresh_token``: JS-readable, ``Path=/``; its value is the refresh
  token's signed ``csrf`` claim and must come back in the ``X-CSRF-TOKEN`` header.

``Secure`` and ``SameSite`` follow ``JWT_COOKIE_SECURE``/``JWT_COOKIE_SAMESITE``
(read only). Max-Age is the customer refresh lifetime, not ``JWT_REFRESH_TOKEN_EXPIRES``.
"""

from flask import Response, current_app, jsonify, make_response, request
from flask_jwt_extended import decode_token, get_csrf_token
from flask_jwt_extended.exceptions import CSRFError, JWTExtendedException
from jwt.exceptions import ExpiredSignatureError, PyJWTError

from app.core.config.constants import CUSTOMER_REFRESH_TOKEN_EXPIRES, TOKEN_TYPE_REFRESH
from app.core.shared.exceptions import AuthenticationError
from app.core.shared.utils.errors import build_error_body
from app.features.membership.auth.domain.token_family import is_customer_claims

CUSTOMER_REFRESH_COOKIE = "customer_refresh_token"
CUSTOMER_CSRF_COOKIE = "customer_csrf_refresh_token"
CUSTOMER_SESSION_PATH = "/api/public/customer-portal/account/session"
CUSTOMER_CSRF_COOKIE_PATH = "/"
CSRF_HEADER = "X-CSRF-TOKEN"


def _flags() -> dict:
    return {
        "secure": bool(current_app.config.get("JWT_COOKIE_SECURE")),
        "samesite": current_app.config.get("JWT_COOKIE_SAMESITE") or "Strict",
    }


def set_customer_session_cookies(response: Response, refresh_token: str) -> None:
    """Set the refresh cookie and its CSRF companion on ``response``."""
    max_age = int(CUSTOMER_REFRESH_TOKEN_EXPIRES.total_seconds())
    response.set_cookie(
        CUSTOMER_REFRESH_COOKIE, refresh_token, max_age=max_age, path=CUSTOMER_SESSION_PATH, httponly=True, **_flags()
    )
    response.set_cookie(
        CUSTOMER_CSRF_COOKIE,
        get_csrf_token(refresh_token),
        max_age=max_age,
        path=CUSTOMER_CSRF_COOKIE_PATH,
        httponly=False,
        **_flags(),
    )


def clear_customer_session_cookies(response: Response) -> Response:
    """Delete both customer session cookies (same name, path and flags as when set)."""
    response.delete_cookie(CUSTOMER_REFRESH_COOKIE, path=CUSTOMER_SESSION_PATH, httponly=True, **_flags())
    response.delete_cookie(CUSTOMER_CSRF_COOKIE, path=CUSTOMER_CSRF_COOKIE_PATH, httponly=False, **_flags())
    return response


def json_with_customer_session(body: dict, status: int, refresh_token: str) -> Response:
    """JSON response (never containing the refresh token) that sets the session cookies."""
    response = make_response(jsonify(body), status)
    set_customer_session_cookies(response, refresh_token)
    return response


def start_customer_session(account, status: int) -> Response:
    """Login/register: new session family, access token + account in the body, refresh token only as cookie (E1)."""
    from app.features.membership.auth.domain.auth_service import AuthService

    tokens = AuthService.generate_tokens(account)
    body = {"access_token": tokens["access_token"], "account": account.to_dict()}
    return json_with_customer_session(body, status, tokens["refresh_token"])


def json_clearing_customer_session(body: dict, status: int = 200) -> Response:
    """JSON response that deletes the session cookies."""
    return clear_customer_session_cookies(make_response(jsonify(body), status))


def customer_session_error(message: str, error_code: str, keep_cookies: bool = False) -> Response:
    """Standard 401 error body; deletes the cookies unless ``keep_cookies``.

    Cookies are kept when they may still be valid (CSRF mismatch, a lost
    multi-tab rotation race whose winner just set the successor cookie) or when
    the client must decide itself (expired/invalid/missing token), as in the
    admin app (``authentication.md``).
    """
    body, status = build_error_body({"error": message, "message": message, "error_code": error_code}, 401)
    response = make_response(jsonify(body), status)
    return response if keep_cookies else clear_customer_session_cookies(response)


def has_customer_refresh_cookie() -> bool:
    """Whether the request carries a customer refresh cookie (even an unusable one)."""
    return bool(request.cookies.get(CUSTOMER_REFRESH_COOKIE))


def decode_customer_refresh_cookie() -> dict:
    """Decode the refresh cookie and enforce the CSRF double-submit.

    The header is checked explicitly first: ``decode_token`` skips the CSRF
    comparison for an empty value. Not checked here (``decode_token`` never
    does): the token type, principal type, blocklist and principal.

    Returns:
        dict: The verified claims.

    Raises:
        AuthenticationError: ``auth.token_missing`` (no cookie), ``auth.csrf_invalid``
            (header missing or not matching), ``auth.token_expired``, ``auth.token_invalid``.
    """
    encoded = request.cookies.get(CUSTOMER_REFRESH_COOKIE)
    if not encoded:
        raise AuthenticationError("Refresh cookie is missing", error_code="auth.token_missing")
    csrf_value = request.headers.get(CSRF_HEADER)
    if not csrf_value:
        raise AuthenticationError("Missing CSRF token", error_code="auth.csrf_invalid")
    try:
        return decode_token(encoded, csrf_value=csrf_value)
    except CSRFError as exc:
        raise AuthenticationError("CSRF token mismatch", error_code="auth.csrf_invalid") from exc
    except ExpiredSignatureError as exc:
        raise AuthenticationError("Token has expired", error_code="auth.token_expired") from exc
    except (JWTExtendedException, PyJWTError) as exc:
        raise AuthenticationError("Invalid token", error_code="auth.token_invalid") from exc


def is_customer_refresh_claims(claims: dict) -> bool:
    """Whether verified ``claims`` are a customer-portal refresh token."""
    return claims.get("type") == TOKEN_TYPE_REFRESH and is_customer_claims(claims)


def decode_customer_refresh_cookie_for_logout() -> dict | None:
    """Claims of the refresh cookie for logout, or None if there is nothing to revoke.

    Like the admin ``decode_refresh_cookie_for_logout``: an expired, invalid or
    non-customer cookie is ignored (the cookies are deleted anyway), but a
    present cookie always needs the matching CSRF header.

    Raises:
        AuthenticationError: ``auth.csrf_invalid`` if a cookie is present and the
            header is missing or does not match.
    """
    try:
        claims = decode_customer_refresh_cookie()
    except AuthenticationError as exc:
        if exc.error_code == "auth.csrf_invalid":
            raise
        return None
    return claims if is_customer_refresh_claims(claims) else None
