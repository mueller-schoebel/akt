"""Self-service change of a user's own email and password in one transaction (#867)."""

from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.exceptions import NotFoundError, PermissionError
from app.features.membership.auth.domain.user_integrity_errors import user_write_error
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_row_locks import lock_user_row
from app.features.membership.auth.domain.user_service import UserService


def _lock_and_verify(user: User, current_password: str, *, for_key_change: bool) -> None:
    """Lock and re-read the own row, then compare the submitted current password with it."""
    lock_user_row(user, for_key_change=for_key_change)
    if not user.check_password(current_password):
        raise PermissionError("Current password is incorrect", error_code="auth.reauth_invalid")


def update_own_credentials(
    user_id: int, *, current_password: str, email: str | None = None, password: str | None = None
) -> User:
    """Change a user's own email and/or password with a single commit.

    Either both changes are committed or neither: a failure in a later step
    (validation or database) rolls back the earlier one, so no new email is
    left behind next to the old password and an unbumped ``token_version``.

    The own row is locked and re-read before ``current_password`` is compared
    and stays locked until the commit.

    Args:
        user_id: The user changing their own credentials.
        current_password: The submitted current password.
        email: The new email, or ``None`` to keep it.
        password: The new plaintext password (strength already checked), or
            ``None`` to keep it.

    Returns:
        The updated user.

    Raises:
        NotFoundError: ``user.not_found`` if the user does not exist.
        PermissionError: ``auth.reauth_invalid`` if ``current_password`` is wrong.
        LockTimeoutError: ``user.busy`` if the row lock is not granted in time.
        AlreadyExistsError: ``user.email_exists`` if another user of the
            organization has the email, found by the pre-check or by the unique
            constraint ``uq_user_org_email`` at commit.
        DatabaseError: ``user.update_failed`` if the commit violates any
            other constraint; any other error propagates after the rollback.
    """
    user = db.session.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found", error_code="user.not_found")
    try:
        _lock_and_verify(user, current_password, for_key_change=email is not None)
        if email is not None:
            UserService.update_user(user_id, commit=False, email=email)
        if password is not None:
            UserService.update_password(user_id, password, commit=False)
        db.session.commit()
    except IntegrityError as e:
        db.session.rollback()
        raise user_write_error(e, message="Failed to update user", error_code="user.update_failed") from e
    except Exception:
        db.session.rollback()
        raise
    return user
