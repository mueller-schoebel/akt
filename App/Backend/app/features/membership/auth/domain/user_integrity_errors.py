"""Translate a database constraint violation on ``user`` into a domain error."""

from sqlalchemy.exc import IntegrityError

from app.core.shared.exceptions import AlreadyExistsError, DatabaseError

_UNIQUE_EMAIL_CONSTRAINT = "uq_user_org_email"
_UNIQUE_USERNAME_CONSTRAINT = "uq_user_org_username"


def user_write_error(error: IntegrityError, *, message: str, error_code: str) -> Exception:
    """Return the domain error for a failed write of a user row.

    Args:
        error: The violation raised at flush or commit.
        message: English log message for any other constraint.
        error_code: Error code for any other constraint.

    Returns:
        ``AlreadyExistsError`` (409 ``user.username_exists`` or
        ``user.email_exists``) for the unique username and email constraints,
        the same answer as the pre-check; otherwise a
        ``DatabaseError`` with ``error_code``.
    """
    constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
    if constraint == _UNIQUE_USERNAME_CONSTRAINT:
        return AlreadyExistsError("Username already exists", error_code="user.username_exists")
    if constraint == _UNIQUE_EMAIL_CONSTRAINT:
        return AlreadyExistsError("Email address already exists", error_code="user.email_exists")
    return DatabaseError(f"{message}: {error!s}", error_code=error_code)
