"""Per-request principal status check behind every ``@jwt_required`` route (AT-348).

Registered as flask-jwt-extended's ``user_lookup_loader``, so it runs inside
``verify_jwt_in_request`` for every protected request, whichever decorator
(``login_required``, ``admin_required``, ``feature_permission_required``,
``customer_account_required``, plain ``@jwt_required``) guards the route. A
signed, unexpired, non-blacklisted token is not enough any more: its
principal must still exist, a User must still be active and belong to the
token's (not soft-deleted) organization, and the token's ``tv`` claim must
match the principal's ``token_version`` (see ``auth/domain/token_version.py``).

The loaded row is what ``flask_jwt_extended.get_current_user()`` returns, so
routes and decorators read current DB state (e.g. the role) instead of claims.

Cost: one primary-key lookup per request (User joined to its Organization),
memoised per token in the WSGI environ (strictly per request; ``g`` can
outlive a request when an app context is already pushed) because a request may verify its JWT more
than once (the org-context ``before_request`` hook plus the route decorator).
Returning ``None`` makes flask-jwt-extended raise ``UserLookupError``, which
``jwt_error_handlers.user_lookup_error_callback`` turns into a 401 carrying the
reason recorded here via :func:`rejection_reason`.
"""

import uuid
from typing import NamedTuple

from flask import request


class Rejection(NamedTuple):
    """Why a token's principal was rejected: log message and API ``error_code``."""

    message: str
    error_code: str


REJECT_INACTIVE = Rejection(message="User not found or inactive", error_code="auth.user_not_found_or_inactive")
REJECT_ORG_DELETED = Rejection(message="Organization has been deleted", error_code="auth.organization_deleted")
REJECT_ORG_MISMATCH = Rejection(message="Token organization does not match the user", error_code="auth.token_invalid")
REJECT_REVOKED = Rejection(message="Token has been revoked", error_code="auth.token_revoked")
# A demo org holds only the visitor principal (role DEMO_ROLE). A pre-hardening
# org-admin row there must never authenticate, whatever DEMO_ENABLED says (AT-152).
REJECT_DEMO_ROLE = Rejection(
    message="Demo organization user without the demo role", error_code="auth.user_not_found_or_inactive"
)

_CACHE_KEY = "tombola.principal_lookup.cache"
_REASON_KEY = "tombola.principal_lookup.reason"


def _lookup_user(user_id: int, claims: dict):
    from app import db
    from app.core.config.constants import DEMO_ROLE
    from app.features.membership.auth.domain.user_model import User
    from app.features.membership.organization.domain.organization_model import (
        Organization,
    )

    row = (
        db.session.query(User, Organization.deleted_at, Organization.is_demo)
        .join(Organization, Organization.id == User.organization_id)
        .filter(User.id == user_id)
        .one_or_none()
    )
    if row is None or not row[0].is_active:
        return None, REJECT_INACTIVE
    if row[1] is not None:
        return None, REJECT_ORG_DELETED
    if str(row[0].organization_id) != str(claims.get("organization_id")):
        return None, REJECT_ORG_MISMATCH
    if row[2] and row[0].role != DEMO_ROLE:
        return None, REJECT_DEMO_ROLE
    return row[0], None


def _lookup(claims: dict):
    from app import db
    from app.features.membership.auth.domain.token_version import is_token_stale
    from app.features.membership.customer_account.domain.models import CustomerAccount
    from app.features.membership.super_admin.domain.super_admin_model import (
        SuperAdmin,
    )

    identity = claims.get("sub")
    principal, reason = None, None
    try:
        if claims.get("principal_type") == "customer_account":
            principal = db.session.get(CustomerAccount, uuid.UUID(str(identity)))
        elif "organization_id" in claims:
            principal, reason = _lookup_user(int(str(identity)), claims)
        else:
            principal = db.session.get(SuperAdmin, int(str(identity)))
    except (TypeError, ValueError):
        principal = None
    if principal is None:
        return None, reason or REJECT_INACTIVE
    if is_token_stale(principal, claims):
        return None, REJECT_REVOKED
    return principal, None


def load_token_principal(jwt_header: dict, jwt_data: dict):
    """``user_lookup_loader``: the token's principal, or None if it must be rejected.

    Args:
        jwt_header: The verified token's header (unused, part of the callback signature).
        jwt_data: The verified token's claims.

    Returns:
        The User, SuperAdmin or CustomerAccount, or None (rejected, see :func:`rejection_reason`).
    """
    cache = request.environ.setdefault(_CACHE_KEY, {})
    key = jwt_data.get("jti")
    if key not in cache:
        cache[key] = _lookup(jwt_data)
    principal, reason = cache[key]
    request.environ[_REASON_KEY] = reason
    return principal


def rejection_reason() -> Rejection:
    """The reason of the last rejected lookup in this request."""
    return request.environ.get(_REASON_KEY) or REJECT_INACTIVE
