"""Guards for the admin user-management routes.

Role validation (AT-353): user management is admin-only, so this is not an
escalation guard: it only makes sure an admin can assign nothing but a known
role. Roles are an allow-list (``USER_ROLES``), checked after stripping
whitespace, so a typo or a padded value fails with ``user.invalid_role``
instead of being stored.

Own credentials (#847 review): an admin's own password or email changes only
through ``PUT /api/auth/profile``, which asks for the current password.
"""

from app.core.config.constants import USER_ROLES
from app.core.shared.exceptions import ValidationError
from app.features.membership.auth.domain.user_model import User


def validate_role(role: str | None) -> str | None:
    """Strip a requested role and check it against ``USER_ROLES``.

    Args:
        role: The raw role from the request body, or ``None`` when not given.

    Returns:
        The stripped role, or ``None`` when no role was given.

    Raises:
        ValidationError: If the stripped role is not in ``USER_ROLES``.
    """
    if role is None:
        return None
    normalized = role.strip()
    if normalized not in USER_ROLES:
        raise ValidationError(
            f"Invalid role '{normalized}'. Allowed: {', '.join(USER_ROLES)}",
            error_code="user.invalid_role",
        )
    return normalized


def validate_is_active(value: object) -> bool:
    """Accept only a JSON boolean for ``is_active`` (#991 review): ``bool("false")`` would be ``True``.

    Args:
        value: The raw ``is_active`` value from the request body.

    Returns:
        The value, unchanged.

    Raises:
        ValidationError: ``user.invalid_is_active`` for anything but ``True``/``False``.
    """
    if not isinstance(value, bool):
        raise ValidationError("is_active must be a boolean", error_code="user.invalid_is_active")
    return value


def comparable_email(email: str) -> str:
    """Normalize an email for an equality check; never raises (#867).

    The stored side may be legacy or seed data that is not normalized or not
    even valid for ``email-validator`` (e.g. special-use domains); such a value
    falls back to its stripped form instead of turning a 400 into a 500.
    """
    try:
        return str(User.validate_email_format(email.strip()))
    except ValueError:
        return email.strip()


def reject_own_credentials_change(caller: User, target_id: int, new_email: str | None = None) -> None:
    """Refuse an admin changing their OWN password or email via user management.

    Without this, a leaked admin access token could bypass the profile's
    re-authentication through the admin endpoints.

    Args:
        caller: The admin making the request.
        target_id: The user the request changes.
        new_email: For an edit, the requested email; ``None`` for a password
            reset. The edit dialog always sends the email, so an unchanged one
            is not a credential change.

    Raises:
        ValidationError: ``user.email_invalid`` for a malformed new email (#68),
            otherwise ``user.self_credentials_via_profile``.
    """
    if caller.id != target_id:
        return
    if new_email is not None and comparable_email(new_email) == comparable_email(caller.email):
        return
    if new_email is not None:
        User.validate_email_format(new_email)
    raise ValidationError(
        "Change your own password or email in your profile",
        error_code="user.self_credentials_via_profile",
    )
