"""Refresh-token rotation (AT-285) — split out of auth_service.py (200-line convention)."""

from datetime import UTC, datetime

from flask import current_app

from app.core.config.constants import (
    DEFAULT_AUTH_SESSION_MAX_AGE,
    DEFAULT_CUSTOMER_SESSION_MAX_AGE,
    LOG_EVENT_JWT_REFRESH_RACE,
    LOG_EVENT_JWT_SESSION_EXPIRED,
    TOKEN_TYPE_REFRESH,
)
from app.core.shared.exceptions import AuthenticationError
from app.features.membership.auth.domain.token_family import (
    is_customer_claims,
    owner_ids,
)


def rotate_refresh_token(principal, refresh_claims):
    """Issue a fresh token pair and revoke the presented refresh token.

    The new pair is minted *before* the old token is revoked, so a failure while
    minting leaves the presented token valid instead of losing the session. The
    revocation (unique ``jti``) still decides a concurrent-refresh race.

    Args:
        principal: The User/SuperAdmin/CustomerAccount the refresh token belongs to.
        refresh_claims: Verified claims of the presented refresh token.

    Returns:
        dict: ``access_token`` and the new ``refresh_token``.

    The session family (``fid``) and original login time (``auth_time``) are carried
    into the new pair; rotation never extends the absolute session lifetime.

    Raises:
        AuthenticationError: ``auth.session_expired`` if the session is older than
            ``AUTH_SESSION_MAX_AGE`` (``CUSTOMER_SESSION_MAX_AGE`` for customer-portal
            tokens); the presented token is revoked, no new pair issued.
        AuthenticationError: ``auth.token_revoked`` if the presented token was
            already revoked (reuse of a rotated-out token, or a concurrent
            refresh with the same token that lost the race).
    """
    from app.features.membership.auth.domain.auth_service import AuthService

    auth_time = refresh_claims.get("auth_time", refresh_claims.get("iat"))
    family_id = refresh_claims.get("fid")
    expires_at = datetime.fromtimestamp(refresh_claims["exp"], tz=UTC)
    owners = owner_ids(refresh_claims)
    max_age = _session_max_age(refresh_claims)
    if datetime.now(UTC).timestamp() - auth_time >= max_age.total_seconds():
        AuthService.revoke_token(
            jti=refresh_claims["jti"],
            token_type=TOKEN_TYPE_REFRESH,
            expires_at=expires_at,
            family_id=family_id,
            **owners,
        )
        current_app.logger.info(
            "Session exceeded its absolute lifetime", extra={"event": LOG_EVENT_JWT_SESSION_EXPIRED, "family_id": family_id}
        )
        raise AuthenticationError("Session lifetime exceeded", error_code="auth.session_expired")

    tokens = AuthService.generate_tokens(principal, family_id=family_id, auth_time=auth_time)
    newly_revoked = AuthService.revoke_token(
        jti=refresh_claims["jti"],
        token_type=TOKEN_TYPE_REFRESH,
        expires_at=expires_at,
        family_id=family_id,
        **owners,
    )
    if not newly_revoked:
        current_app.logger.warning(
            "Concurrent refresh with the same token lost the rotation race",
            extra={"event": LOG_EVENT_JWT_REFRESH_RACE, "jti": refresh_claims["jti"], "family_id": family_id},
        )
        raise AuthenticationError("Token has been revoked", error_code="auth.token_revoked")
    return tokens


def _session_max_age(claims):
    """Absolute session lifetime for the principal type of ``claims`` (each type has its own setting)."""
    if is_customer_claims(claims):
        return current_app.config.get("CUSTOMER_SESSION_MAX_AGE", DEFAULT_CUSTOMER_SESSION_MAX_AGE)
    return current_app.config.get("AUTH_SESSION_MAX_AGE", DEFAULT_AUTH_SESSION_MAX_AGE)
