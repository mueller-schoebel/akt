"""Bounded wait for row locks between the draw and its year guards (#1049).

The draw locks its year's ``year_metadata`` row ``FOR UPDATE``; customer
deletions and the year-lock guards take ``FOR KEY SHARE`` on it. Without a
bound, a hanging draw blocked those requests (and their Gunicorn workers)
indefinitely, and the other way round. ``lock_rows`` runs just the lock
statement under a transaction-local Postgres ``lock_timeout`` and turns the
resulting ``LockNotAvailable`` (SQLSTATE 55P03) into a ``LockTimeoutError``
(409). The user management and the profile use it for their user row locks.
"""

from collections.abc import Sequence
from typing import Any

from flask import current_app, has_app_context
from sqlalchemy import Executable, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config.db_lock_settings import DEFAULT_DB_LOCK_TIMEOUT_MS
from app.core.shared.exceptions import LockTimeoutError

LOCK_NOT_AVAILABLE = "55P03"

_SET_LOCK_TIMEOUT = text("SELECT set_config('lock_timeout', :value, true)")


def _lock_timeout_ms() -> int:
    """``DB_LOCK_TIMEOUT_MS`` of the app, read per call so tests can override it."""
    if has_app_context():
        return int(current_app.config.get("DB_LOCK_TIMEOUT_MS", DEFAULT_DB_LOCK_TIMEOUT_MS))
    return DEFAULT_DB_LOCK_TIMEOUT_MS


def _is_lock_not_available(error: OperationalError) -> bool:
    """Whether ``error`` is Postgres' lock_timeout error (psycopg 3 or psycopg2)."""
    orig = error.orig
    return (getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)) == LOCK_NOT_AVAILABLE


def lock_rows(
    session: Session, statement: Executable, *, error_code: str, message: str
) -> Sequence[Any]:
    """Run the lock ``statement`` with ``lock_timeout`` = ``DB_LOCK_TIMEOUT_MS``.

    Only this statement gets the bound: the previous ``lock_timeout`` is
    restored afterwards, so the rest of the caller's transaction keeps its
    normal waits. On a timeout the transaction is aborted; the caller's
    session is rolled back by the request teardown or the deletion service.

    Args:
        session: The org session that takes the lock.
        statement: The locking ``SELECT ... FOR UPDATE/KEY SHARE``.
        error_code: ``error_code`` of the ``LockTimeoutError`` on a timeout.
        message: English log/API message of that error.

    Returns:
        The statement's scalars (first column of each row).

    Raises:
        LockTimeoutError: If the lock was not granted within the timeout.
    """
    previous: str = session.execute(text("SELECT current_setting('lock_timeout')")).scalar_one()
    session.execute(_SET_LOCK_TIMEOUT, {"value": f"{_lock_timeout_ms()}ms"})
    try:
        rows: Sequence[Any] = session.execute(statement).scalars().all()
    except OperationalError as exc:
        if not _is_lock_not_available(exc):
            raise
        raise LockTimeoutError(message, error_code=error_code) from exc
    session.execute(_SET_LOCK_TIMEOUT, {"value": previous})
    return rows
