"""Guards that keep every organization administrable (#991, security audit F-2).

Two rules for the admin user-management paths:

- **No self-lockout:** an admin may not demote or deactivate their own account
  (``user.self_lockout``). Unchanged values are not a change: the edit dialog
  always resends role and active flag. Self-delete has its own, older guard
  (``user.delete_self_forbidden``).
- **Never the last admin:** demoting, deactivating or deleting the last active
  admin of an organization is refused (``user.last_admin``).

The last-admin check and the write it allows run in one transaction (principle
``pruefung-und-schreiben-atomar``): ``lock_target_for_change`` locks the
organization's active admin rows and the target, re-reads them and decides on
the locked rows until the commit. The same lock re-checks that the acting admin
is still an active admin, for every change that needs re-authentication.

Lock order is always the admin set (ordered by id) before a single row. The
locks themselves live in ``user_row_locks``. Password resets and permission
changes use ``lock_actor_and_target`` directly.
"""

from app import db
from app.core.shared.exceptions import ValidationError
from app.features.membership.auth.domain.admin_reauth import (
    ADMIN_ROLE,
    update_reauth_actions,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_role_guard import comparable_email
from app.features.membership.auth.domain.user_row_locks import (
    lock_active_admins,
    lock_user_row,
)


def removes_active_admin(user: User, *, new_role: str | None = None, new_is_active: bool | None = None) -> bool:
    """Return whether the change takes an active admin's admin access away.

    Args:
        user: The user as currently stored.
        new_role: The requested role, or ``None`` when not sent.
        new_is_active: The requested active flag, or ``None`` when not sent.

    Returns:
        ``True`` for an active admin whose role changes away from admin or who
        is deactivated.
    """
    if user.role != ADMIN_ROLE or not user.is_active:
        return False
    return (new_role is not None and new_role != ADMIN_ROLE) or new_is_active is False


def reject_self_lockout(caller: User, target: User, *, new_role: str | None, new_is_active: bool | None) -> None:
    """Refuse an admin demoting or deactivating their own account.

    Args:
        caller: The admin making the request.
        target: The user the request changes.
        new_role: The requested role, or ``None`` when not sent.
        new_is_active: The requested active flag, or ``None`` when not sent.

    Raises:
        ValidationError: ``user.self_lockout``.
    """
    if caller.id != target.id:
        return
    if removes_active_admin(target, new_role=new_role, new_is_active=new_is_active):
        raise ValidationError(
            "Admins cannot demote or deactivate their own account",
            error_code="user.self_lockout",
        )


def lock_target_for_change(
    target: User,
    *,
    new_role: str | None = None,
    new_email: str | None = None,
    new_is_active: bool | None = None,
    deleting: bool = False,
    actor_id: int | None = None,
) -> None:
    """Lock ``target`` for a change, and first the org's active admins if the change is protected.

    Call before any change to ``target`` is flushed, in the transaction that
    writes the change; the locks hold until that transaction ends. Afterwards
    ``target`` reflects the locked row.

    A protected change needs re-authentication (or, without an actor, removes an
    active admin). Any other change locks only the target row. If the locked row
    shows that the change is protected after all, that row lock is released
    (savepoint) and both locks are taken in the regular order.

    Args:
        target: The user to change or delete.
        new_role: The requested role, or ``None`` when not sent.
        new_email: The requested email, or ``None`` when not sent.
        new_is_active: The requested active flag, or ``None`` when not sent.
        deleting: ``True`` when ``target`` is deleted.
        actor_id: The acting admin, re-checked under the admin lock; ``None``
            for self-service and trusted tooling (CLI).

    Raises:
        PermissionError: ``auth.admin_required`` if the actor is no longer an
            active admin of the organization.
        NotFoundError: ``user.not_found`` if ``target`` no longer exists.
        LockTimeoutError: ``user.busy`` if a lock is not granted in time.
        ValidationError: ``user.last_admin`` if ``target`` is the last active admin.
    """

    def _removes_admin() -> bool:
        if deleting:
            return bool(target.role == ADMIN_ROLE and target.is_active)
        return removes_active_admin(target, new_role=new_role, new_is_active=new_is_active)

    def _is_protected() -> bool:
        if actor_id is None:
            return _removes_admin()
        if deleting:
            return bool(target.role == ADMIN_ROLE)
        return bool(update_reauth_actions(target, new_role, new_email, new_is_active))

    for_key_change = deleting or (new_email is not None and comparable_email(new_email) != target.email)
    if not _is_protected():
        savepoint = db.session.begin_nested()
        try:
            lock_user_row(target, for_key_change=for_key_change)
            protected = _is_protected()
        except Exception:
            savepoint.rollback()
            raise
        if not protected:
            savepoint.commit()
            return
        savepoint.rollback()
    admin_ids = lock_actor_and_target(target, actor_id, for_key_change=for_key_change)
    if _removes_admin() and admin_ids == {target.id}:
        raise ValidationError(
            "The last active admin of an organization cannot be demoted, deactivated or deleted",
            error_code="user.last_admin",
        )


def lock_actor_and_target(target: User, actor_id: int | None, *, for_key_change: bool = False) -> set[int]:
    """Lock the org's active admins, then ``target``, and re-check the actor's admin role.

    Afterwards the actor and ``target`` reflect the locked rows.

    Args:
        target: The user the request changes.
        actor_id: The acting admin, or ``None`` for trusted tooling without one.
        for_key_change: ``True`` if ``target`` is deleted or its email changes.

    Returns:
        The ids of the organization's active admins.
    """
    admin_ids = lock_active_admins(target.organization_id, actor_id)
    lock_user_row(target, for_key_change=for_key_change)
    return admin_ids
