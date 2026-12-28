"""Session-family revocation and refresh-reuse handling (AT-326).

Every login starts a *family* (``fid`` claim); rotation carries it forward.
Revoking a family inserts one marker row (``jti`` == family id, TTL = the
refresh lifetime of the family's principal type, see ``refresh_lifetime_for``);
``TokenBlacklist.is_revoked`` finds it with the same unique-index lookup as a
single token, so no per-token bookkeeping is needed.
"""

import uuid
from datetime import UTC, datetime, timedelta

from flask import current_app
from sqlalchemy.exc import IntegrityError

from app import db
from app.core.config.constants import (
    CUSTOMER_REFRESH_TOKEN_EXPIRES,
    DEFAULT_REFRESH_REUSE_GRACE,
    LOG_EVENT_JWT_REFRESH_RACE,
    LOG_EVENT_JWT_REFRESH_REUSE,
    LOG_EVENT_JWT_REFRESH_REUSE_BLOCKED,
    TOKEN_TYPE_FAMILY,
)
from app.features.membership.auth.domain.security_log_fields import (
    client_ip,
    principal_type_of,
)
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.token_issuance import is_audit_token_claims


def revoke_family(family_id, expires_at):
    """Revoke every access and refresh token of one session family.

    The marker row carries no owner id (``user_id``/``customer_account_id``):
    it does not cascade when the account is deleted and stays until its TTL.
    Harmless, it holds only the family UUID; the family's own token rows do cascade.

    Args:
        family_id: The ``fid`` claim shared by the session's tokens.
        expires_at: When the marker may be cleaned up (the latest any token of
            the family can still be valid, i.e. now + refresh lifetime).

    Returns:
        True if this call revoked the family, False if it already was (also when
        a concurrent request inserted the marker first).
    """
    if TokenBlacklist.is_revoked(family_id):
        return False
    db.session.add(
        TokenBlacklist(jti=family_id, token_type=TOKEN_TYPE_FAMILY, family_id=family_id, expires_at=expires_at)
    )
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return False
    return True


def revoke_session_tokens(claims_list):
    """Revoke the given tokens and their whole session families (logout).

    Earlier tokens of the same family (other tabs, pre-rotation copies) would
    otherwise stay valid until they expire; other sessions are untouched.

    Audit-broker tokens (``audit`` claim) are revoked by ``jti`` only: all of
    them share one family per audit window, so revoking it would end every
    other auditor's token and every token issued later in that window.

    Args:
        claims_list: Verified claims of the tokens presented at logout.
    """
    from app.features.membership.auth.domain.auth_service import AuthService

    for claims in claims_list:
        AuthService.revoke_token(
            jti=claims["jti"],
            token_type=claims.get("type", "access"),
            expires_at=datetime.fromtimestamp(claims["exp"], tz=UTC),
            family_id=claims.get("fid"),
            **owner_ids(claims),
        )
    session_families: dict[str, timedelta] = {}
    for claims in claims_list:
        if claims.get("fid") and not is_audit_token_claims(claims):
            lifetime = refresh_lifetime_for(claims)
            session_families[claims["fid"]] = max(lifetime, session_families.get(claims["fid"], lifetime))
    for family_id, lifetime in session_families.items():
        revoke_family(family_id, datetime.now(UTC) + lifetime)


def is_customer_claims(claims) -> bool:
    """Return True if ``claims`` belong to a customer-portal (CustomerAccount) token."""
    return bool(claims.get("principal_type") == "customer_account")


def owner_ids(claims) -> dict:
    """Return the ``revoke_token`` owner kwargs (``user_id``, ``customer_account_id``) for ``claims``.

    Org users get ``user_id``, customer-portal accounts ``customer_account_id``
    (so their rows cascade with the account), SuperAdmins neither.

    Args:
        claims: Verified claims of the token being revoked.

    Returns:
        dict: ``user_id`` and ``customer_account_id``, each an id or None.
    """
    return {
        "user_id": int(claims["sub"]) if "organization_id" in claims else None,
        "customer_account_id": uuid.UUID(claims["sub"]) if is_customer_claims(claims) else None,
    }


def refresh_lifetime_for(claims) -> timedelta:
    """Return the refresh-token lifetime of the principal type that ``claims`` belong to.

    A family marker must outlive every token of its family; if it expired first,
    the cleanup would drop it and un-rotated tokens of a revoked family would be
    valid again. Customer-portal tokens live ``CUSTOMER_REFRESH_TOKEN_EXPIRES``,
    org/super-admin tokens ``JWT_REFRESH_TOKEN_EXPIRES`` from the app config.

    Args:
        claims: Verified claims of a token of the family.

    Returns:
        timedelta: The refresh lifetime to use for the family marker's TTL.
    """
    if is_customer_claims(claims):
        return CUSTOMER_REFRESH_TOKEN_EXPIRES
    return _refresh_lifetime()


def _grace_window():
    return current_app.config.get("AUTH_REFRESH_REUSE_GRACE", DEFAULT_REFRESH_REUSE_GRACE)


def _refresh_lifetime() -> timedelta:
    lifetime = current_app.config["JWT_REFRESH_TOKEN_EXPIRES"]
    return lifetime if isinstance(lifetime, timedelta) else timedelta(seconds=lifetime)


def handle_refresh_reuse(claims) -> bool:
    """React to a revoked refresh token being presented.

    Inside the grace window after its rotation the replay is treated as a
    multi-tab race and only logged (``jwt.refresh_race``). Later, it signals a
    possibly stolen cookie: the whole family is revoked and ``jwt.refresh_reuse``
    is logged once with the family id, principal type and client IP (no
    account data). A replay into an already revoked family logs
    ``jwt.refresh_reuse_blocked``.

    Args:
        claims: Verified claims of the presented refresh token.

    Returns:
        True if the replay was a grace-window race (the session lives on, so the
        caller must not delete the cookies), False if the session is dead.
    """
    jti, family_id = claims.get("jti"), claims.get("fid")
    # principal_type tells customer, org-user and super-admin reuse apart (#996, #1069);
    # client_ip is the trusted-proxy-resolved address, as in jwt.token_revoked.
    extra = {"jti": jti, "family_id": family_id, "principal_type": principal_type_of(claims), "client_ip": client_ip()}
    row = TokenBlacklist.query.filter_by(jti=jti).first()
    revoked_at = row.revoked_at if row else None
    if revoked_at is not None and revoked_at.tzinfo is None:
        revoked_at = revoked_at.replace(tzinfo=UTC)
    if revoked_at is not None and datetime.now(UTC) - revoked_at <= _grace_window():
        current_app.logger.info("Rotated refresh token re-presented within grace window", extra={**extra, "event": LOG_EVENT_JWT_REFRESH_RACE})
        return True
    if family_id is None:
        current_app.logger.warning("Revoked refresh token presented", extra={**extra, "event": LOG_EVENT_JWT_REFRESH_REUSE})
        return False
    if revoke_family(family_id, datetime.now(UTC) + refresh_lifetime_for(claims)):
        current_app.logger.warning("Rotated refresh token reused; session family revoked", extra={**extra, "event": LOG_EVENT_JWT_REFRESH_REUSE})
    else:
        current_app.logger.warning("Refresh token of revoked family presented", extra={**extra, "event": LOG_EVENT_JWT_REFRESH_REUSE_BLOCKED})
    return False
