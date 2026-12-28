"""CustomerAccount JWT decorator, split out of auth.py to stay under the file-length limit.

See app.core.shared.utils.auth for the User/SuperAdmin-level auth decorators
this complements. A CustomerAccount is a third, distinct JWT principal type
(HAP-22, Account Mode) — global, not org-scoped, with no admin role.
"""

from functools import wraps


def customer_account_required(fn):
    """Require the current principal to be an authenticated CustomerAccount.

    A CustomerAccount token carries an explicit `principal_type` claim
    (unlike User/SuperAdmin, which are disambiguated only by the presence
    or absence of `organization_id`) — see AuthService.generate_tokens.
    This decorator checks that claim positively rather than by exclusion,
    so it can never accidentally accept a User or SuperAdmin token.

    Args:
        fn: The route handler function to wrap.

    Returns:
        Wrapped function that requires a valid JWT belonging to a CustomerAccount.
    """
    from flask_jwt_extended import get_jwt, jwt_required

    from app.core.shared.exceptions import PermissionError

    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        claims = get_jwt()
        if claims.get("principal_type") != "customer_account":
            raise PermissionError(
                "Customer account access required",
                error_code="auth.customer_account_required",
            )
        return fn(*args, **kwargs)

    return wrapper


def get_current_customer_account_id() -> str:
    """Return the calling CustomerAccount's id (UUID string) from the JWT identity.

    Safe to call unconditionally in any route already wrapped in
    `customer_account_required`, which guarantees the claim shape.

    Returns:
        The CustomerAccount's id, as the UUID string stored in the JWT `sub`.
    """
    from flask_jwt_extended import get_jwt_identity

    identity: str = get_jwt_identity()
    return identity
