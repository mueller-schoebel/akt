"""Feature-permission decorator, split out of auth.py to stay under the file-length limit.

See app.core.shared.utils.auth for the JWT-level auth decorators
(admin_required, super_admin_required) this complements.
"""

from functools import wraps
from typing import Any


def permission_key(feature: str, level: str) -> str:
    """Build the stored grant key for one feature and access level (AT-353).

    Args:
        feature: One of app.core.config.constants.PERMISSION_FEATURES.
        level: One of app.core.config.constants.PERMISSION_LEVELS.

    Returns:
        The ``"<feature>:<level>"`` string stored in ``UserPermission.feature``.
    """
    from app.core.config.constants import PERMISSION_KEY_SEPARATOR

    return f"{feature}{PERMISSION_KEY_SEPARATOR}{level}"


def required_level_for_method(method: str) -> str:
    """Map an HTTP method to the access level it needs (GET/HEAD/OPTIONS = read).

    Args:
        method: The HTTP request method, e.g. ``"GET"``.

    Returns:
        ``PERMISSION_LEVEL_READ`` for safe methods, otherwise
        ``PERMISSION_LEVEL_WRITE``.
    """
    from app.core.config.constants import (
        PERMISSION_LEVEL_READ,
        PERMISSION_LEVEL_WRITE,
        PERMISSION_READ_METHODS,
    )

    return PERMISSION_LEVEL_READ if method.upper() in PERMISSION_READ_METHODS else PERMISSION_LEVEL_WRITE


def _holds_any(user_id: int, keys: list[str]) -> bool:
    """Return whether the user holds at least one of the given grant keys."""
    from app import db
    from app.features.membership.auth.domain.user_permission_model import UserPermission

    return (
        db.session.query(UserPermission)
        .filter(UserPermission.user_id == user_id, UserPermission.feature.in_(keys))
        .first()
        is not None
    )


def _needs_no_grants(user: Any) -> bool:
    """Return whether the user's role bypasses ``UserPermission`` grants.

    Role from the DB row loaded for this request, not the claim (AT-348).
    Demo visitors: the request-level allowlist (demo_access, a before_request
    hook that runs for every request) has already accepted this method+route.
    They hold no UserPermission grants by design, so no second check here.
    """
    from app.core.config.constants import DEMO_ROLE

    return user.role in ("admin", DEMO_ROLE)


def has_write_permission(feature: str) -> bool:
    """Return whether the current principal may write ``feature``.

    For routes whose own feature differs from a second one they only
    sometimes change. Same rules as ``feature_permission_required``.

    Args:
        feature: One of app.core.config.constants.PERMISSION_FEATURES.
    """
    from flask_jwt_extended import get_current_user

    from app.core.config.constants import PERMISSION_LEVEL_WRITE
    from app.features.membership.auth.domain.user_model import User

    user = get_current_user()
    return isinstance(user, User) and (
        _needs_no_grants(user)
        or _holds_any(user.id, [permission_key(feature, PERMISSION_LEVEL_WRITE)])
    )


def feature_permission_required(feature: str, level: str | None = None):
    """Require the current principal to be an org-admin User or hold ``feature`` at the needed level.

    Unlike admin_required/super_admin_required this takes an argument, so
    it's a decorator factory rather than a plain decorator. Admins bypass
    entirely — checked on the User row the per-request principal lookup
    already loaded (AT-348), not on the JWT ``role`` claim — because
    modeling "admin" as bulk-granted UserPermission rows would require
    backfilling every admin each time PERMISSION_FEATURES gains an entry
    (see Docs/documentation/specs/platform/auth/permission-model.md). Everyone else needs
    an explicit UserPermission grant for ``feature`` at the level the
    request needs (AT-353): GET/HEAD/OPTIONS need ``read``, every other
    method needs ``write``. A ``write`` grant also satisfies a read check.
    SuperAdmins are rejected the same way admin_required rejects them —
    this is strictly an org-scoped check.

    Args:
        feature: One of app.core.config.constants.PERMISSION_FEATURES.
        level: Optional fixed level (``"read"``/``"write"``) overriding the
            HTTP-method mapping. Omit it for normal routes.

    Returns:
        A decorator that wraps a route handler with this check.

    Raises:
        ValueError: If ``feature`` or ``level`` isn't known. Raised at
            decoration time (route registration / app startup), not at
            request time, so a typo fails loudly and immediately.
    """
    from app.core.config.constants import (
        PERMISSION_FEATURES,
        PERMISSION_LEVEL_READ,
        PERMISSION_LEVEL_WRITE,
        PERMISSION_LEVELS,
    )

    if feature not in PERMISSION_FEATURES:
        raise ValueError(f"Unknown permission feature: {feature!r}")
    if level is not None and level not in PERMISSION_LEVELS:
        raise ValueError(f"Unknown permission level: {level!r}")

    read_key = permission_key(feature, PERMISSION_LEVEL_READ)
    write_key = permission_key(feature, PERMISSION_LEVEL_WRITE)

    def decorator(fn):
        from flask import request
        from flask_jwt_extended import get_current_user, jwt_required

        from app.core.shared.exceptions import PermissionError
        from app.features.membership.auth.domain.user_model import User

        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not isinstance(user, User):
                raise PermissionError("Feature permission required", error_code="auth.feature_permission_required")
            if _needs_no_grants(user):
                return fn(*args, **kwargs)

            needed = level or required_level_for_method(request.method)
            accepted = [write_key, read_key] if needed == PERMISSION_LEVEL_READ else [write_key]
            if _holds_any(user.id, accepted):
                return fn(*args, **kwargs)
            if needed == PERMISSION_LEVEL_WRITE and _holds_any(user.id, [read_key]):
                raise PermissionError("Write permission required", error_code="auth.write_permission_required")
            raise PermissionError("Feature permission required", error_code="auth.feature_permission_required")

        return wrapper

    return decorator
