"""Let only one gunicorn worker run a scheduled job at a time.

Each worker has its own in-process scheduler, so every job fires in all of them.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import text

from app import db

# Advisory locks are database-wide; the schema name keeps parallel test workers apart.
_TRY_LOCK = text("SELECT pg_try_advisory_xact_lock(hashtext(current_schema() || ':job:' || :job_id))")


@contextmanager
def job_lock(job_id: str) -> Iterator[bool]:
    """Try to take the Postgres advisory lock of a job, without waiting.

    The lock has a connection of its own and lives until that transaction ends,
    so commits and rollbacks of the job do not release it. Look up the work to do
    only after taking the lock: another worker may just have finished it.

    Args:
        job_id: The scheduler id of the job.

    Yields:
        True if this worker holds the lock, False if another one does.
    """
    with db.engine.connect() as connection:
        yield bool(connection.execute(_TRY_LOCK, {"job_id": job_id}).scalar())
