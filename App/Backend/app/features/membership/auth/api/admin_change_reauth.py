"""Guards, locks and re-authentication of the admin user changes, in one fixed order (#868, #991).

What needs no lock is refused first (self-lockout, missing current password,
weak new password). Then the rows are locked, the protected actions are decided
on the locked rows and the current password is compared. The caller writes in
the same transaction.
"""

from app.core.shared.utils.validation import validate_password_strength
from app.features.membership.auth.api.reauth_rate_limit import (
    require_admin_reauth,
    require_submitted_password,
)
from app.features.membership.auth.domain.admin_lockout_guard import (
    lock_target_for_change,
    reject_self_lockout,
)
from app.features.membership.auth.domain.admin_reauth import (
    ACTION_CREATE_ADMIN,
    ACTION_DELETE_ADMIN,
    ACTION_DELETE_USER,
    ADMIN_ROLE,
    update_reauth_actions,
    user_status_actions,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_row_locks import lock_active_admins


def authorize_create(caller: User, *, role: str, password: str) -> list[str]:
    """Authorize ``POST /users`` and check the new password's strength.

    Args:
        caller: The admin making the request.
        role: The validated role of the new user.
        password: The new user's password.

    Returns:
        The re-auth-protected actions, empty for a non-admin.
    """
    actions = [ACTION_CREATE_ADMIN] if role == ADMIN_ROLE else []
    require_submitted_password(caller, actions=actions, target_id=None)
    validate_password_strength(password)
    if actions:
        lock_active_admins(caller.organization_id, caller.id)
        require_admin_reauth(caller, actions=actions, target_id=None)
    return actions


def authorize_update(
    caller: User, target: User, *, new_role: str | None, new_email: str | None, new_is_active: bool | None
) -> list[str]:
    """Authorize ``PUT /users/<id>`` and lock the rows it depends on.

    Args:
        caller: The admin making the request.
        target: The user the request changes.
        new_role: The validated requested role, or ``None`` when not sent.
        new_email: The requested email, or ``None`` when not sent.
        new_is_active: The requested active flag, or ``None`` when not sent.

    Returns:
        The actions to audit: the re-auth-protected ones plus a non-admin's status change.
    """
    reject_self_lockout(caller, target, new_role=new_role, new_is_active=new_is_active)
    target_id = target.id
    actions = update_reauth_actions(target, new_role, new_email, new_is_active)
    require_submitted_password(caller, actions=actions, target_id=target_id)
    lock_target_for_change(
        target, new_role=new_role, new_email=new_email, new_is_active=new_is_active, actor_id=caller.id
    )
    actions = update_reauth_actions(target, new_role, new_email, new_is_active)
    require_admin_reauth(caller, actions=actions, target_id=target_id)
    return actions + user_status_actions(target, new_is_active)


def authorize_delete(caller: User, target: User) -> list[str]:
    """Authorize ``DELETE /users/<id>`` and lock the rows it depends on.

    Args:
        caller: The admin making the request.
        target: The user to delete.

    Returns:
        The action to audit: ``[ACTION_DELETE_ADMIN]`` (re-auth-protected) for an
        admin target, otherwise ``[ACTION_DELETE_USER]``.
    """

    def _actions() -> list[str]:
        return [ACTION_DELETE_ADMIN] if target.role == ADMIN_ROLE else []

    target_id = target.id
    require_submitted_password(caller, actions=_actions(), target_id=target_id)
    lock_target_for_change(target, deleting=True, actor_id=caller.id)
    actions = _actions()
    require_admin_reauth(caller, actions=actions, target_id=target_id)
    return actions or [ACTION_DELETE_USER]
