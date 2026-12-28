"""Self-service change of a user's own email and password in one transaction (#867)."""

from sqlalchemy.exc import IntegrityError

from app import db
from app.core.shared.exceptions import AlreadyExistsError, DatabaseError, NotFoundError
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_service import UserService

_UNIQUE_EMAIL_CONSTRAINT = "uq_user_org_email"


def _violated_constraint(error: IntegrityError) -> str | None:
    """Name of the constraint behind an ``IntegrityError``, if the driver reports one."""
    return getattr(getattr(error.orig, "diag", None), "constraint_name", None)


def update_own_credentials(user_id: int, email: str | None = None, password: str | None = None) -> User:
    """Change a user's own email and/or password with a single commit.

    Either both changes are committed or neither: a failure in a later step
    (validation or database) rolls back the earlier one, so no new email is
    left behind next to the old password and an unbumped ``token_version``.

    Args:
        user_id: The user changing their own credentials.
        email: The new email, or ``None`` to keep it.
        password: The new plaintext password (strength already checked), or
            ``None`` to keep it.

    Returns:
        The updated user.

    Raises:
        NotFoundError: ``user.not_found`` if the user does not exist.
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
        if email is not None:
            UserService.update_user(user_id, commit=False, email=email)
        if password is not None:
            UserService.update_password(user_id, password, commit=False)
        db.session.commit()
    except IntegrityError as e:
        db.session.rollback()
        if _violated_constraint(e) == _UNIQUE_EMAIL_CONSTRAINT:
            raise AlreadyExistsError("Email address already exists", error_code="user.email_exists") from e
        raise DatabaseError(f"Failed to update user: {e!s}", error_code="user.update_failed") from e
    except Exception:
        db.session.rollback()
        raise
    return user
