"""Shared authentication utilities.

Contains a small login_required wrapper around flask_jwt_extended's
@jwt_required decorator, and a revocation check (backed by the DB
TokenBlacklist model, DSGVO-32-02) used by the JWTManager
token_in_blocklist_loader. Shared across route modules.
"""

from functools import wraps

from flask import request
from flask_jwt_extended import jwt_required

from app.core.shared.utils.customer_account_auth import (
    customer_account_required,
    get_current_customer_account_id,
)
from app.core.shared.utils.feature_permission import feature_permission_required
from app.core.shared.utils.jwt_error_handlers import register_jwt_error_handlers

__all__ = [
    "login_required",
    "check_if_token_revoked",
    "register_jwt_error_handlers",
    "get_current_principal",
    "admin_required",
    "super_admin_required",
    "feature_permission_required",
    "customer_account_required",
    "get_current_customer_account_id",
]

_REVOCATION_CACHE_KEY = "tombola.token_revocation.cache"


def login_required(fn):
    """Wrap a route to require JWT authentication.

    Args:
        fn: The route handler function to wrap.

    Returns:
        Wrapped function that requires valid JWT token.
    """

    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        return fn(*args, **kwargs)

    return wrapper


def check_if_token_revoked(jwt_header, jwt_payload):
    """Return True if the token's jti or its session family (``fid``) is in the DB-backed TokenBlacklist.

    This function matches the signature expected by
    `JWTManager.token_in_blocklist_loader`. Previously checked an
    in-memory set, which silently forgot every revocation on worker
    restart and never shared state across workers (DSGVO-32-02).

    One request verifies its JWT several times (``before_request`` hooks plus
    the route decorator), so the result is kept per token in the WSGI environ:
    strictly per request, like ``principal_lookup``. The next request always
    asks the database again.
    """
    from app.features.membership.auth.domain.token_blacklist_model import (
        TokenBlacklist,
    )

    cache = request.environ.setdefault(_REVOCATION_CACHE_KEY, {})
    key = (jwt_payload.get("jti"), jwt_payload.get("fid"))
    if key not in cache:
        cache[key] = TokenBlacklist.is_revoked(*key)
    return cache[key]


def get_current_principal():
    """Return the current request's User or SuperAdmin.

    The row is loaded and status-checked once per request by
    ``principal_lookup.load_token_principal`` (AT-348); this helper only hands
    out what ``flask_jwt_extended.get_current_user()`` already holds.

    Deliberately returns ``None`` for a CustomerAccount token: this helper's
    callers (``/api/auth/profile``, ``/api/auth/refresh``) are
    User/SuperAdmin-only mainline routes; CustomerAccount has its own
    endpoints (``app/features/membership/customer_account/api/routes.py``).

    Returns:
        User | SuperAdmin | None: The current principal, or None for a
        CustomerAccount token.
    """
    from flask_jwt_extended import get_current_user, get_jwt

    if get_jwt().get("principal_type") == "customer_account":
        return None
    # Resolved (and status-checked) once per request by principal_lookup (AT-348).
    return get_current_user()


def admin_required(fn):
    """Require the current principal to be an org-admin User.

    Raises PermissionError (403) if the JWT belongs to a non-admin User or
    to a SuperAdmin (SuperAdmin routes are a separate concern — this
    decorator is specifically for org-admin-only User endpoints).

    Args:
        fn: The route handler function to wrap.

    Returns:
        Wrapped function that requires a valid JWT belonging to an org-admin.
    """
    from flask_jwt_extended import get_current_user, jwt_required

    from app.core.shared.exceptions import PermissionError
    from app.features.membership.auth.domain.user_model import User

    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        # The role comes from the DB row loaded for this request, not the claim (AT-348).
        user = get_current_user()
        if not isinstance(user, User) or user.role != "admin":
            raise PermissionError("Admin access required", error_code="auth.admin_required")
        return fn(*args, **kwargs)

    return wrapper


def super_admin_required(fn):
    """Require the current principal to be a SuperAdmin (no organization_id claim).

    Raises PermissionError (403) if the JWT belongs to a User (org-scoped,
    regardless of role) rather than a SuperAdmin — the two principal types
    are mutually exclusive, this is not a stronger version of admin_required.

    Also rejects a CustomerAccount token (HAP-22): that principal type also
    carries no `organization_id`, so without this explicit check it would
    otherwise pass this decorator by the same absence-based test a User
    token fails — closing that gap is the only reason this check exists
    here rather than relying on `organization_id` absence alone.

    Args:
        fn: The route handler function to wrap.

    Returns:
        Wrapped function that requires a valid JWT belonging to a SuperAdmin.
    """
    from flask_jwt_extended import get_jwt, jwt_required

    from app.core.shared.exceptions import PermissionError

    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        claims = get_jwt()
        if "organization_id" in claims or claims.get("principal_type") == "customer_account":
            raise PermissionError("Super admin access required", error_code="auth.super_admin_required")
        return fn(*args, **kwargs)

    return wrapper
