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
organization's active admin rows with ``SELECT ... FOR UPDATE`` and decides on
the freshly read rows. Two admins demoting each other at the same time are thus
serialised: the second request waits for the first commit, re-reads the admin
set and is refused. The same lock re-checks that the acting admin is still an
active admin, so a parallel demotion of the actor cannot slip through.

The routes lock before they decide which changes need re-auth
(``lock_for_admin_update`` / ``lock_for_admin_delete``), so that decision is
made on the locked row, not on an older snapshot. Password resets and permission
changes lock with ``lock_actor_and_target``, in the same order.
"""

from sqlalchemy.exc import InvalidRequestError

from app import db
from app.core.shared.exceptions import (
    NotFoundError,
    PermissionError,
    ValidationError,
)
from app.features.membership.auth.domain.admin_reauth import (
    ACTION_DELETE_ADMIN,
    ADMIN_ROLE,
    update_reauth_actions,
)
from app.features.membership.auth.domain.user_model import User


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


def lock_for_admin_update(
    caller: User, target: User, *, new_role: str | None, new_email: str | None, new_is_active: bool | None
) -> list[str]:
    """Run the lockout guards for ``PUT /users/<id>`` and return the re-auth actions, decided after the lock.

    Args:
        caller: The admin making the request.
        target: The user the request changes.
        new_role: The validated requested role, or ``None`` when not sent.
        new_email: The requested email, or ``None`` when not sent.
        new_is_active: The requested active flag, or ``None`` when not sent.

    Returns:
        The re-auth-protected actions the change performs.
    """
    reject_self_lockout(caller, target, new_role=new_role, new_is_active=new_is_active)
    lock_target_for_change(target, new_role=new_role, new_is_active=new_is_active, actor_id=caller.id)
    return update_reauth_actions(target, new_role, new_email, new_is_active)


def lock_for_admin_delete(caller: User, target: User) -> list[str]:
    """Run the last-admin guard for ``DELETE /users/<id>`` and return the re-auth actions, decided after the lock.

    Args:
        caller: The admin making the request.
        target: The user to delete.

    Returns:
        ``[ACTION_DELETE_ADMIN]`` for an admin target, otherwise empty.
    """
    lock_target_for_change(target, deleting=True, actor_id=caller.id)
    return [ACTION_DELETE_ADMIN] if target.role == ADMIN_ROLE else []


def lock_target_for_change(
    target: User,
    *,
    new_role: str | None = None,
    new_is_active: bool | None = None,
    deleting: bool = False,
    actor_id: int | None = None,
) -> None:
    """Lock ``target`` for a change, and the org's active admins if the change can remove one.

    Call before any change to ``target`` is flushed, in the transaction that
    writes the change; the locks hold until that transaction ends. Afterwards
    ``target`` reflects the locked row, so decisions made from it (such as the
    re-auth actions) are not based on an older snapshot.

    Lock order is always the admin set (ordered by id) before a single row:

    - A target that the snapshot shows as an active admin, and a change that
      can remove it, takes the admin lock straight away.
    - Any other target takes only its own row lock (cheap path). If the locked
      row turns out to be an active admin that the change would remove, the
      admin lock is taken as well.

    Args:
        target: The user to change or delete.
        new_role: The requested role, or ``None`` when not sent.
        new_is_active: The requested active flag, or ``None`` when not sent.
        deleting: ``True`` when ``target`` is deleted.
        actor_id: The acting admin, re-checked under the admin lock; ``None``
            for trusted tooling (CLI) without an acting user.

    Raises:
        PermissionError: ``auth.admin_required`` if the actor is no longer an
            active admin of the organization.
        ValidationError: ``user.last_admin`` if ``target`` is the last active admin.
    """
    might_remove = deleting or new_is_active is False or (new_role is not None and new_role != ADMIN_ROLE)
    if might_remove and target.role == ADMIN_ROLE and target.is_active:
        _lock_admins_and_check(target, actor_id)
        return
    db.session.refresh(target, with_for_update=True)
    if might_remove and target.role == ADMIN_ROLE and target.is_active:
        _lock_admins_and_check(target, actor_id)


def lock_actor_and_target(target: User, actor_id: int | None) -> set[int]:
    """Lock the org's active admins and ``target``, and re-check the actor's admin role.

    Same lock order as ``lock_target_for_change``: admin set first, then the single row.
    Afterwards the actor and ``target`` reflect the locked rows.

    Args:
        target: The user the request changes.
        actor_id: The acting admin, or ``None`` for trusted tooling without one.

    Returns:
        The ids of the organization's active admins.

    Raises:
        PermissionError: ``auth.admin_required`` if the actor is not an active admin.
        NotFoundError: ``user.not_found`` if ``target`` no longer exists.
    """
    admins = (
        User.query.filter(
            User.organization_id == target.organization_id,
            User.role == ADMIN_ROLE,
            User.is_active.is_(True),
        )
        .order_by(User.id)
        .with_for_update()
        .populate_existing()
        .all()
    )
    admin_ids = {admin.id for admin in admins}
    if actor_id is not None and actor_id not in admin_ids:
        raise PermissionError("Admin access required", error_code="auth.admin_required")
    if target.id not in admin_ids:
        # Not (or no longer) an active admin: re-read it under a lock, nothing to protect.
        try:
            db.session.refresh(target, with_for_update=True)
        except InvalidRequestError as exc:  # the row is gone
            raise NotFoundError("User not found", error_code="user.not_found") from exc
    return admin_ids


def _lock_admins_and_check(target: User, actor_id: int | None) -> None:
    """Lock the org's active admins (``SELECT ... FOR UPDATE``) and refuse removing the last one."""
    if lock_actor_and_target(target, actor_id) == {target.id}:
        raise ValidationError(
            "The last active admin of an organization cannot be demoted, deactivated or deleted",
            error_code="user.last_admin",
        )
