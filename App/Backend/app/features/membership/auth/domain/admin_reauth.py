"""Re-authentication and audit log for admin-privilege actions on other accounts (#868).

A leaked short-lived admin access token must not be enough to set up lasting
admin access. The user-management actions that could do so need the calling
admin's current password, like ``PUT /api/auth/profile`` for the own account:

- creating a user with role ``admin``,
- changing a user's role to ``admin``,
- resetting the password of any other user,
- changing the email of another admin,
- demoting, deactivating, reactivating or deleting an admin (#991),
- granting a user a feature permission it does not hold yet (#991).

Revoking permissions and deactivating or deleting a non-admin need no password.

Every such action, and every status change or deletion of a non-admin, is written to the audit log with ids only (actor, target,
organization, action; never an email or a username): ``audit.admin_privileged_action``
on success, ``audit.admin_reauth_missing`` / ``audit.admin_reauth_failed`` for a
refusal; a breach of the shared rate limit logs ``audit.reauth_rate_limited``.

A missing password is a 400 and a wrong one a 403, like in the profile, never a
401: the frontend answers a 401 with a token refresh and a replay of the request.
"""

import logging
from typing import NoReturn

from flask import current_app

from app.core.config.constants import (
    LOG_EVENT_AUDIT_ADMIN_PRIVILEGED_ACTION,
    LOG_EVENT_AUDIT_ADMIN_REAUTH_FAILED,
    LOG_EVENT_AUDIT_ADMIN_REAUTH_MISSING,
)
from app.core.shared.exceptions import PermissionError, ValidationError
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_role_guard import comparable_email
from app.features.membership.auth.domain.user_row_locks import ADMIN_ROLE

ACTION_CREATE_ADMIN = "create_admin"
ACTION_PROMOTE_TO_ADMIN = "promote_to_admin"
ACTION_RESET_ADMIN_PASSWORD = "reset_admin_password"  # nosec B105 - audit action name, not a secret
ACTION_RESET_USER_PASSWORD = "reset_user_password"  # nosec B105 - audit action name, not a secret
ACTION_CHANGE_ADMIN_EMAIL = "change_admin_email"
ACTION_DEMOTE_ADMIN = "demote_admin"
ACTION_DEACTIVATE_ADMIN = "deactivate_admin"
ACTION_DELETE_ADMIN = "delete_admin"
ACTION_REACTIVATE_ADMIN = "reactivate_admin"
ACTION_GRANT_PERMISSIONS = "grant_permissions"
# Audited only, no re-authentication (see ``user_status_actions`` and ``authorize_delete``).
ACTION_DEACTIVATE_USER = "deactivate_user"
ACTION_REACTIVATE_USER = "reactivate_user"
ACTION_DELETE_USER = "delete_user"


def update_reauth_actions(
    target: User, new_role: str | None, new_email: str | None, new_is_active: bool | None = None
) -> list[str]:
    """Return the re-auth-protected actions a ``PUT /users/<id>`` would perform.

    Based on an actual change, not on the payload: the edit dialog always sends
    email and role, so an unchanged value never asks for the password.

    Args:
        target: The user being edited (already scoped to the caller's organization).
        new_role: The validated requested role, or ``None`` when not sent.
        new_email: The requested email, or ``None`` when not sent.
        new_is_active: The requested active flag, or ``None`` when not sent.

    Returns:
        The protected actions, empty when no re-authentication is needed.
    """
    actions = []
    if new_role == ADMIN_ROLE and target.role != ADMIN_ROLE:
        actions.append(ACTION_PROMOTE_TO_ADMIN)
    if (
        target.role == ADMIN_ROLE
        and new_email is not None
        and comparable_email(new_email) != comparable_email(target.email)
    ):
        actions.append(ACTION_CHANGE_ADMIN_EMAIL)
    if target.role == ADMIN_ROLE and new_role is not None and new_role != ADMIN_ROLE:
        actions.append(ACTION_DEMOTE_ADMIN)
    if target.role == ADMIN_ROLE and target.is_active and new_is_active is False:
        actions.append(ACTION_DEACTIVATE_ADMIN)
    if target.role == ADMIN_ROLE and not target.is_active and new_is_active is True:
        actions.append(ACTION_REACTIVATE_ADMIN)
    return actions


def user_status_actions(target: User, new_is_active: bool | None) -> list[str]:
    """Return the status change of a non-admin, which is audited but needs no password.

    Separate from ``update_reauth_actions`` because that result also decides on
    the password and the admin locks; it covers status changes of admins.

    Args:
        target: The user as currently stored (locked row).
        new_is_active: The requested active flag, or ``None`` when not sent.

    Returns:
        One action if the flag of a non-admin changes, otherwise empty.
    """
    if target.role == ADMIN_ROLE or new_is_active is None or target.is_active == new_is_active:
        return []
    return [ACTION_REACTIVATE_USER if new_is_active else ACTION_DEACTIVATE_USER]


def verify_admin_reauth(caller: User, current_password: str | None, *, actions: list[str], target_id: int | None) -> None:
    """Check the calling admin's current password before a protected action.

    Every refusal is audit-logged (ids only) before the error is raised.

    Args:
        caller: The admin making the request.
        current_password: The submitted ``current_password`` as parsed by
            ``reauth_rate_limit.submitted_current_password`` (``None`` if absent).
        actions: The protected actions the request performs (for the audit log).
        target_id: The affected user, or ``None`` for a user not yet created.

    Raises:
        ValidationError: ``auth.reauth_required`` if no password was sent.
        PermissionError: ``auth.reauth_invalid`` if the password is wrong.
    """
    if current_password is None:
        reject_missing_reauth(caller, actions=actions, target_id=target_id)
    if not caller.check_password(current_password):
        reject_invalid_reauth(caller, actions=actions, target_id=target_id)


def reject_missing_reauth(caller: User, *, actions: list[str], target_id: int | None) -> NoReturn:
    """Audit-log and refuse a protected action without a ``current_password``.

    Args:
        caller: The admin making the request.
        actions: The protected actions the request would perform.
        target_id: The affected user, or ``None`` for a user not yet created.

    Raises:
        ValidationError: Always, ``auth.reauth_required``.
    """
    _audit_all(logging.WARNING, LOG_EVENT_AUDIT_ADMIN_REAUTH_MISSING, caller, target_id, actions)
    raise ValidationError(
        "This action requires your current password",
        error_code="auth.reauth_required",
    )


def reject_invalid_reauth(caller: User, *, actions: list[str], target_id: int | None) -> NoReturn:
    """Audit-log and refuse a wrong or malformed (non-string) ``current_password``.

    Args:
        caller: The admin making the request.
        actions: The protected actions the request would perform.
        target_id: The affected user, or ``None`` for a user not yet created.

    Raises:
        PermissionError: Always, ``auth.reauth_invalid``.
    """
    _audit_all(logging.WARNING, LOG_EVENT_AUDIT_ADMIN_REAUTH_FAILED, caller, target_id, actions)
    raise PermissionError(
        "Current password is incorrect",
        error_code="auth.reauth_invalid",
    )


def log_admin_privileged_action(caller: User, target_id: int, actions: list[str]) -> None:
    """Write one audit event per action that was carried out.

    Args:
        caller: The admin who performed the action.
        target_id: The affected user.
        actions: The audited actions performed.
    """
    _audit_all(logging.INFO, LOG_EVENT_AUDIT_ADMIN_PRIVILEGED_ACTION, caller, target_id, actions)


def _audit_all(level: int, event: str, caller: User, target_id: int | None, actions: list[str]) -> None:
    """Emit one structured audit log record per action, with ids only (no PII)."""
    for action in actions:
        current_app.logger.log(
            level,
            event,
            extra={
                "event": event,
                "actor_id": caller.id,
                "target_id": target_id,
                "organization_id": str(caller.organization_id),
                "action": action,
            },
        )
