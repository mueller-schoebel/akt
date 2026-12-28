"""Row locks on ``user`` rows with a bounded wait (``lock_timeout.lock_rows``).

Both helpers re-read the locked rows into the session, so decisions made
afterwards rest on the stored state, and answer 409 ``user.busy`` when a row is
not granted within ``DB_LOCK_TIMEOUT_MS``.

The default mode is ``FOR NO KEY UPDATE``: it excludes other writers of the row,
but not inserts that reference it (revoked tokens, permissions). Changes that
delete the row or write a uniquely indexed column (``email``) need ``FOR UPDATE``.
"""

from uuid import UUID

from sqlalchemy import select

from app import db
from app.core.shared.db.lock_timeout import lock_rows
from app.core.shared.exceptions import NotFoundError, PermissionError
from app.features.membership.auth.domain.user_model import User

ADMIN_ROLE = "admin"
_BUSY_MESSAGE = "The user is being changed by another request"


def lock_user_row(user: User, *, for_key_change: bool = False) -> None:
    """Lock and re-read a single user row until the transaction ends.

    Args:
        user: The user to lock; reflects the locked row afterwards.
        for_key_change: ``True`` if the row is deleted or its email changes.

    Raises:
        NotFoundError: ``user.not_found`` if the row no longer exists.
        LockTimeoutError: ``user.busy`` if the lock is not granted in time.
    """
    statement = (
        select(User)
        .where(User.id == user.id, User.organization_id == user.organization_id)
        .with_for_update(key_share=not for_key_change)
        .execution_options(populate_existing=True)
    )
    if not lock_rows(db.session(), statement, error_code="user.busy", message=_BUSY_MESSAGE):
        raise NotFoundError("User not found", error_code="user.not_found")


def lock_active_admins(organization_id: UUID, actor_id: int | None) -> set[int]:
    """Lock an organization's active admins (ordered by id) and re-check the actor.

    Call before any single user row is locked, so every path uses the same order.

    Args:
        organization_id: The organization whose admins are locked.
        actor_id: The acting admin, or ``None`` for trusted tooling without one.

    Returns:
        The ids of the organization's active admins.

    Raises:
        PermissionError: ``auth.admin_required`` if the actor is not an active admin.
        LockTimeoutError: ``user.busy`` if a lock is not granted in time.
    """
    statement = (
        select(User)
        .where(
            User.organization_id == organization_id,
            User.role == ADMIN_ROLE,
            User.is_active.is_(True),
        )
        .order_by(User.id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    admins = lock_rows(db.session(), statement, error_code="user.busy", message=_BUSY_MESSAGE)
    admin_ids = {admin.id for admin in admins}
    if actor_id is not None and actor_id not in admin_ids:
        raise PermissionError("Admin access required", error_code="auth.admin_required")
    return admin_ids
