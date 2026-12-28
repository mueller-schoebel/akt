"""One shared rate-limit budget and one parsing rule for the caller's current password.

``PUT /profile`` and the re-auth-protected user-management routes (#868) count
against the same bucket per principal, so guessing ``current_password`` cannot
gain extra attempts by spreading over several endpoints or hopping IPs.

The limiter's "carries a password" predicate and the verifier read the value
through the same helper (``submitted_current_password``), so a request the
limiter lets through uncounted can never reach a password check.
"""

from flask import Response, current_app, jsonify, request
from flask_jwt_extended import get_jwt
from flask_limiter import RequestLimit

from app import limiter
from app.core.config.constants import LOG_EVENT_AUDIT_REAUTH_RATE_LIMITED
from app.core.shared.exceptions import InvalidTypeError
from app.features.membership.auth.domain.admin_reauth import (
    reject_invalid_reauth,
    reject_missing_reauth,
    verify_admin_reauth,
)
from app.features.membership.auth.domain.security_log_fields import principal_type_of
from app.features.membership.auth.domain.user_model import User

# Same budget as /login.
REAUTH_RATE_LIMIT = "5 per 15 minutes"
REAUTH_RATE_LIMIT_SCOPE = "reauth"
# User management only (#991 review): every password-carrying request counts here on
# entry, so parallel guesses stay bounded while only wrong ones drain the 15-minute budget.
REAUTH_BURST_LIMIT = "10 per minute"
REAUTH_BURST_SCOPE = "reauth-burst"


def reauth_rate_limit_key() -> str:
    """Rate-limit key per principal for current-password checks.

    Runs after ``jwt_required`` (decorator order), so the verified claims are
    available. The principal type is part of the key (#867): a CustomerAccount
    token also reaches ``PUT /profile`` and, like a SuperAdmin token, carries no
    ``organization_id``, so ids of different principal types must not share a
    bucket.
    """
    claims = get_jwt()
    principal = principal_type_of(claims)
    if principal == "user":
        principal = f"user:{claims['organization_id']}"
    return f"reauth:{principal}:{claims['sub']}"


def submitted_current_password() -> str | None:
    """Return the request's ``current_password``, the single parsing rule for limiter and verifier.

    Returns:
        The submitted password, or ``None`` when the body is not a JSON object
        (including a non-JSON content type) or the field is absent, ``null`` or
        empty.

    Raises:
        InvalidTypeError: ``auth.reauth_invalid`` if the field holds a
            non-string value.
    """
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return None
    value = body.get("current_password")
    if value is None or (isinstance(value, str) and not value):
        return None
    if not isinstance(value, str):
        raise InvalidTypeError("current_password must be a string", error_code="auth.reauth_invalid")
    return value


def carries_no_current_password() -> bool:
    """Exempt user-management requests without ``current_password`` from the budget.

    Such a request either needs no re-authentication or is refused with
    ``auth.reauth_required`` before any password is checked, so it cannot be
    used to guess. Counting it would throttle ordinary admin edits. A
    malformed (non-string) value is counted, never exempted.
    """
    try:
        return submitted_current_password() is None
    except InvalidTypeError:
        return False


def require_submitted_password(caller: User, *, actions: list[str], target_id: int | None) -> str | None:
    """Return the submitted ``current_password``, refusing a missing or malformed one if ``actions`` need it.

    Does not compare the password, so routes call it before they lock any row.

    Args:
        caller: The admin making the request.
        actions: The protected actions the request performs; empty means no check.
        target_id: The affected user, or ``None`` for a user not yet created.

    Raises:
        ValidationError: ``auth.reauth_required`` if no password was sent.
        PermissionError: ``auth.reauth_invalid`` if it is not a string.
    """
    if not actions:
        return None
    try:
        current_password = submitted_current_password()
    except InvalidTypeError:
        reject_invalid_reauth(caller, actions=actions, target_id=target_id)
    if current_password is None:
        reject_missing_reauth(caller, actions=actions, target_id=target_id)
    return current_password


def require_admin_reauth(caller: User, *, actions: list[str], target_id: int | None) -> None:
    """Verify the caller's current password when ``actions`` is non-empty (#868).

    Takes the arguments of ``require_submitted_password`` and raises the same
    errors, plus ``auth.reauth_invalid`` for a wrong password.
    """
    if actions:
        current_password = require_submitted_password(caller, actions=actions, target_id=target_id)
        verify_admin_reauth(caller, current_password, actions=actions, target_id=target_id)


def log_reauth_rate_limited(_limit: RequestLimit) -> Response:
    """Audit-log a breach of the shared budget (ids only) and answer 429 ``auth.rate_limited``.

    The error code lets the SPA show a translated message instead of a raw
    limiter text, without changing how other routes' 429s are rendered.

    Returns:
        The 429 JSON response.
    """
    claims = get_jwt()
    current_app.logger.warning(
        LOG_EVENT_AUDIT_REAUTH_RATE_LIMITED,
        extra={
            "event": LOG_EVENT_AUDIT_REAUTH_RATE_LIMITED,
            "actor_id": str(claims.get("sub")),
            "principal_type": principal_type_of(claims),
            "endpoint": request.endpoint,
            "method": request.method,
        },
    )
    response = jsonify(dict(error="Too many attempts", error_code="auth.rate_limited"))  # noqa: C408 - keyword form for the error_code parity check
    response.status_code = 429
    return response


def is_wrong_reauth(response: Response) -> bool:
    """Return whether a response refused a wrong or malformed ``current_password``."""
    if response.status_code != 403:
        return False
    body = response.get_json(silent=True)
    return isinstance(body, dict) and body.get("error_code") == "auth.reauth_invalid"


def reauth_limit():
    """Shared current-password budget for user-management routes (#868, #991).

    Requests without ``current_password`` are not counted. Two limits apply:

    - the 15-minute budget shared with ``PUT /profile`` counts only wrong
      passwords here (``deduct_when``), so a correct password (granting
      permissions to many helpers, removing several admins) never locks the
      admin out;
    - a per-minute burst limit counts every password-carrying request on
      entry, because a budget deducted after the response would let many
      parallel guesses pass its pre-check while bcrypt is still running (#867).

    Place it below ``admin_required`` so the JWT is verified before the key is built.

    Returns:
        The decorator applying both limits.
    """
    budget = limiter.shared_limit(
        REAUTH_RATE_LIMIT,
        scope=REAUTH_RATE_LIMIT_SCOPE,
        key_func=reauth_rate_limit_key,
        exempt_when=carries_no_current_password,
        deduct_when=is_wrong_reauth,
        on_breach=log_reauth_rate_limited,
    )
    burst = limiter.shared_limit(
        REAUTH_BURST_LIMIT,
        scope=REAUTH_BURST_SCOPE,
        key_func=reauth_rate_limit_key,
        exempt_when=carries_no_current_password,
        on_breach=log_reauth_rate_limited,
    )

    def decorator(view):
        return budget(burst(view))

    return decorator

