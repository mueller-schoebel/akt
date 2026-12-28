"""Bounded wait for the draw's year lock and for user row locks (#1049)."""

import os

DEFAULT_DB_LOCK_TIMEOUT_MS = 10_000


class DbLockSettings:
    """Config mixin: how long a request waits for a draw/year or user row lock."""

    # Postgres lock_timeout (milliseconds) for the year_metadata row locks
    # the draw, the customer deletions and the year-lock guards take, and for
    # the user row locks of the user management and the profile
    # (app/core/shared/db/lock_timeout.py). A request that does not get the
    # lock in time is answered with 409 instead of blocking its worker.
    # Keep it above a normal draw's duration (deletions are meant to wait
    # out a running draw) and well below GUNICORN_TIMEOUT (60 s by default).
    DB_LOCK_TIMEOUT_MS = int(
        os.getenv("DB_LOCK_TIMEOUT_MS", str(DEFAULT_DB_LOCK_TIMEOUT_MS))
    )
