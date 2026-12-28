"""Access/refresh token minting — split out of auth_service.py (200-line convention)."""

import uuid
from datetime import UTC, datetime

from flask_jwt_extended import create_access_token, create_refresh_token

from app.core.config.constants import (
    CUSTOMER_ACCESS_TOKEN_EXPIRES,
    CUSTOMER_REFRESH_TOKEN_EXPIRES,
)
from app.features.membership.auth.domain.token_version import VERSION_CLAIM
from app.features.membership.auth.domain.user_model import User
from app.features.membership.customer_account.domain.models import CustomerAccount


def generate_tokens(principal, family_id=None, auth_time=None):
    """Generate access and refresh tokens for a User, SuperAdmin, or CustomerAccount.

    Every token pair carries ``fid`` (session family) and ``auth_time`` (login
    time, epoch seconds) in both tokens (AT-326; customer-portal tokens since #996,
    so their cookie session has reuse detection and an absolute lifetime); a fresh
    login starts a new family, rotation passes the existing values.

    Args:
        principal: The authenticated User, SuperAdmin, or CustomerAccount.
        family_id: Existing session family to continue (rotation); new one if omitted.
        auth_time: Original login time to carry forward (rotation); now if omitted.

    Returns:
        dict: ``access_token`` and ``refresh_token``.
    """
    # None -> flask-jwt-extended uses the app-config lifetime.
    access_expires = refresh_expires = None
    claims = principal_claims(principal)
    if isinstance(principal, CustomerAccount):
        access_expires = CUSTOMER_ACCESS_TOKEN_EXPIRES
        refresh_expires = CUSTOMER_REFRESH_TOKEN_EXPIRES
    claims["fid"] = family_id or str(uuid.uuid4())
    claims["auth_time"] = auth_time if auth_time is not None else int(datetime.now(UTC).timestamp())

    access_token = create_access_token(
        identity=str(principal.id),
        additional_claims=claims,
        expires_delta=access_expires,
    )
    # The refresh token needs the same organization_id claim as the access
    # token: get_current_principal() (used by RefreshToken) disambiguates
    # User vs SuperAdmin by that claim's presence, and it inspects
    # whichever token is currently presented — including the refresh
    # token itself during a /refresh call.
    refresh_claims = claims
    if isinstance(principal, CustomerAccount):
        # The customer cookie session (#996) checks this claim by hand; set it
        # explicitly instead of relying on the admin app's global
        # JWT_COOKIE_CSRF_PROTECT, which flask-jwt-extended uses to add it.
        refresh_claims = {**claims, "csrf": str(uuid.uuid4())}
    refresh_jwt = create_refresh_token(
        identity=str(principal.id),
        additional_claims=refresh_claims,
        expires_delta=refresh_expires,
    )

    return {"access_token": access_token, "refresh_token": refresh_jwt}


def principal_claims(principal):
    """Return the identity claims every token of ``principal`` carries (no ``fid``/``auth_time``).

    Shared by :func:`generate_tokens` and the audit token broker (AT-310), so
    a broker-issued token looks to every route exactly like a login token.

    Args:
        principal: A User, SuperAdmin, or CustomerAccount.

    Returns:
        dict: The additional JWT claims, including the ``tv`` token-version claim.
    """
    if isinstance(principal, User):
        claims = {
            "username": principal.username,
            "role": principal.role,
            "organization_id": str(principal.organization_id),
            # Never relied upon for backend enforcement of anything
            # security-sensitive — see User.is_in_demo_org()'s docstring.
            "is_demo_org": principal.is_in_demo_org(),
        }
    elif isinstance(principal, CustomerAccount):
        # No organization_id, no role: a CustomerAccount is global and
        # spans orgs. The explicit principal_type claim is what lets
        # customer_account_required (and super_admin_required's
        # narrowing) distinguish this from a SuperAdmin token, which
        # also carries no organization_id. Deliberately no `email`
        # claim: nothing reads it (routes use get_jwt_identity()), and
        # a JWT is signed, not encrypted — persisting it in the token
        # (and thus in the PWA's localStorage) would expose the address
        # to anything that can read the token for no functional benefit.
        claims = {"principal_type": "customer_account"}
    else:
        claims = {"username": principal.username}
    # AT-348 revocation counter — in the shared builder so broker-issued
    # audit tokens (AT-310) are revoked by a token_version bump like any other.
    claims[VERSION_CLAIM] = principal.token_version or 0
    return claims


def is_audit_token_claims(claims) -> bool:
    """Return whether verified ``claims`` belong to a broker-issued audit token (AT-310).

    The broker sets ``audit`` to the boolean ``True``; any other value (also a
    truthy one) is not an audit token. Shared by the logout revocation and the
    audit-token request guard so both decide the same way (#867).

    Args:
        claims: Decoded JWT claims.

    Returns:
        bool: ``True`` only if the ``audit`` claim is exactly ``True``.
    """
    return claims.get("audit") is True
