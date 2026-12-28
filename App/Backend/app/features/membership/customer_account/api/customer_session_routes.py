"""Cookie-based customer-portal session: refresh and logout (#996).

Registered on ``customer_account_ns`` via the import at the bottom of
``routes.py``. The refresh cookie is only ever sent to ``/account/session/*``.
"""

import logging

from flask import current_app
from flask_jwt_extended import get_jwt, verify_jwt_in_request
from flask_jwt_extended.exceptions import JWTExtendedException
from flask_restx import Resource
from jwt.exceptions import PyJWTError

from app import limiter
from app.core.config.constants import LOG_EVENT_JWT_CUSTOMER_REFRESH_REJECTED
from app.core.shared.common_models import error_model, message_model
from app.core.shared.exceptions import AuthenticationError
from app.core.shared.utils.principal_lookup import (
    load_token_principal,
    rejection_reason,
)
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.token_family import (
    handle_refresh_reuse,
    is_customer_claims,
    revoke_session_tokens,
)
from app.features.membership.customer_account.api.api_models import (
    customer_account_ns,
    session_refresh_response,
)
from app.features.membership.customer_account.api.customer_auth_cookies import (
    customer_session_error,
    decode_customer_refresh_cookie,
    decode_customer_refresh_cookie_for_logout,
    has_customer_refresh_cookie,
    is_customer_refresh_claims,
    json_clearing_customer_session,
    json_with_customer_session,
)


class CustomerSessionRejectedError(AuthenticationError):
    """A refresh was rejected; ``keep_cookies`` says whether the response may delete them."""

    def __init__(self, message: str, error_code: str, keep_cookies: bool) -> None:
        """Store the error and whether the cookies must survive the response."""
        super().__init__(message, error_code=error_code)
        self.keep_cookies = keep_cookies


def verify_customer_refresh_cookie():
    """Run every check ``@jwt_required(refresh=True)`` would, for the customer cookie.

    Order matters: the token type and principal type are checked before the
    blocklist, so a foreign (admin) refresh token can never trigger reuse
    handling, i.e. revoke an admin family, through this endpoint.

    Returns:
        tuple: (claims, CustomerAccount).

    Raises:
        CustomerSessionRejectedError: With the same ``error_code`` values as the admin refresh.
    """
    try:
        claims = decode_customer_refresh_cookie()
    except AuthenticationError as exc:
        raise CustomerSessionRejectedError(str(exc), exc.error_code, keep_cookies=True) from exc
    if not is_customer_refresh_claims(claims) or not claims.get("fid"):
        # No fid: a pre-#996 token (once handed out in the JSON body) must never become a cookie session.
        raise CustomerSessionRejectedError("Invalid token", error_code="auth.token_invalid", keep_cookies=True)
    if TokenBlacklist.is_revoked(claims["jti"], claims["fid"]):
        race = handle_refresh_reuse(claims)
        raise CustomerSessionRejectedError("Token has been revoked", error_code="auth.token_revoked", keep_cookies=race)
    account = load_token_principal({}, claims)
    if account is None:
        message, error_code = rejection_reason()
        raise CustomerSessionRejectedError(message, error_code, keep_cookies=False)
    return claims, account


# Per client IP, same limiter as login/register. A PWA refreshes at most a few
# times per tab and hour; this only stops scripted hammering.
SESSION_RATE_LIMIT = "30 per minute"


# Routine client states (no session yet, stale CSRF cookie): INFO, so they cannot flood WARNING alerts.
_ROUTINE_REJECTIONS = {"auth.token_missing", "auth.csrf_invalid"}


def _log_rejection(error_code: str) -> None:
    level = logging.INFO if error_code in _ROUTINE_REJECTIONS else logging.WARNING
    current_app.logger.log(
        level,
        "Customer session refresh rejected",
        extra={"event": LOG_EVENT_JWT_CUSTOMER_REFRESH_REJECTED, "error_code": error_code, "principal_type": "customer_account"},
    )


@customer_account_ns.route("/session/refresh")
class CustomerSessionRefresh(Resource):
    """Rotate the customer refresh cookie and return a new access token."""

    @customer_account_ns.doc("customer_session_refresh")
    @customer_account_ns.response(200, "Token refreshed", session_refresh_response)
    @customer_account_ns.response(401, "Missing, invalid, revoked or expired cookie / CSRF header", error_model)
    @customer_account_ns.response(429, "Rate limit exceeded", error_model)
    @limiter.limit(SESSION_RATE_LIMIT)
    def post(self):
        """Refresh via ``customer_refresh_token`` cookie plus ``X-CSRF-TOKEN`` header.

        The presented token is revoked and a successor set as cookie; the
        session family and ``auth_time`` carry over, so ``CUSTOMER_SESSION_MAX_AGE``
        caps the session (``auth.session_expired``). Re-presenting a rotated
        token after the grace window revokes the whole family.
        """
        try:
            claims, account = verify_customer_refresh_cookie()
            tokens = AuthService.rotate_refresh_token(account, claims)
        except CustomerSessionRejectedError as exc:
            _log_rejection(exc.error_code)
            return customer_session_error(str(exc), exc.error_code, keep_cookies=exc.keep_cookies)
        except AuthenticationError as exc:
            # token_revoked here = lost a concurrent rotation: the winner's cookie must survive.
            _log_rejection(exc.error_code)
            keep = exc.error_code == "auth.token_revoked"
            return customer_session_error(str(exc), exc.error_code, keep_cookies=keep)
        body = {"access_token": tokens["access_token"], "account": account.to_dict()}
        return json_with_customer_session(body, 200, tokens["refresh_token"])


@customer_account_ns.route("/session/logout")
class CustomerSessionLogout(Resource):
    """End the customer session: revoke the presented tokens and their family, delete the cookies."""

    @customer_account_ns.doc("customer_session_logout", security="jwt")
    @customer_account_ns.response(200, "Logout successful", message_model)
    @customer_account_ns.response(401, "No credentials, or CSRF header missing/invalid", error_model)
    @customer_account_ns.response(429, "Rate limit exceeded", error_model)
    @limiter.limit(SESSION_RATE_LIMIT)
    def post(self):
        """Logout with the cookie plus ``X-CSRF-TOKEN`` and/or a Bearer access token.

        A valid customer Bearer token is always revoked with its family (it
        proves the caller holds the session, a cross-site page cannot send it).
        The cookie's token is revoked only with a matching CSRF header; without
        one the answer is 401 ``auth.csrf_invalid`` and the cookies are **kept**,
        so a cross-site POST can neither log the user out nor delete the cookies.
        A cookie of another subject than the Bearer token is left alone.
        Non-customer tokens are ignored.
        """
        access_claims = _optional_customer_access_claims()
        if access_claims is None and not has_customer_refresh_cookie():
            raise AuthenticationError("Authorization token is missing", error_code="auth.token_missing")
        try:
            refresh_claims = decode_customer_refresh_cookie_for_logout()
        except AuthenticationError as exc:
            if access_claims:
                revoke_session_tokens([access_claims])
            _log_rejection(exc.error_code)
            return customer_session_error(str(exc), exc.error_code, keep_cookies=True)
        if access_claims and refresh_claims and access_claims["sub"] != refresh_claims["sub"]:
            current_app.logger.warning("Customer logout with access token and refresh cookie of different subjects")
            refresh_claims = None
        revoke_session_tokens([claims for claims in (access_claims, refresh_claims) if claims])
        return json_clearing_customer_session({"message": "Logout successful"})


def _optional_customer_access_claims() -> dict | None:
    """Claims of a valid customer Bearer access token, or None (absent/expired/invalid/revoked/not a customer)."""
    try:
        verify_jwt_in_request(optional=True, locations=["headers"])
    except (JWTExtendedException, PyJWTError):
        return None
    claims = get_jwt()
    return claims if claims and is_customer_claims(claims) else None
