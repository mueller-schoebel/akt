"""Run a job about once a day, however often the backend restarts.

An interval job's timer lives in memory and starts again with every process.
The scheduler therefore only asks every hour (and shortly after each start)
whether a job is due; the answer comes from the last successful run, which is
stored in ``app_settings``. A failed run is not recorded and is retried an hour
later.

Each gunicorn worker has its own scheduler. A Postgres advisory lock lets one of
them run the job; the others skip it, either because the lock is taken or
because they then see the new record.
"""

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from flask import Flask
from sqlalchemy import text

from app import db
from app.features.membership.organization.domain.app_setting_model import AppSetting

logger = logging.getLogger(__name__)

# Just under a day, so that the hourly check does not push the run back an hour each day.
MIN_INTERVAL = timedelta(hours=23)

# Advisory locks are database-wide; the schema name keeps parallel test workers apart.
_TRY_LOCK = text(
    "SELECT pg_try_advisory_xact_lock(hashtext(current_schema() || ':daily_job:' || :job_id))"
)


def last_success_key(job_id: str) -> str:
    """Return the ``app_settings`` key that holds a job's last successful run.

    The anonymizer knows these keys (``APP_SETTINGS_ALLOWLIST``); a new daily
    job needs its key there.

    Args:
        job_id: The scheduler id of the job.

    Returns:
        The key; its value is the time of the run in Unix seconds (UTC).
    """
    return f"job_last_success_{job_id}"


def run_daily_job(app: Flask, job_id: str, job: Callable[[Flask], bool | None]) -> None:
    """Run ``job`` if its last success is about a day old and no other worker runs it.

    Args:
        app: The Flask application the job runs against.
        job_id: The scheduler id of the job.
        job: The job itself. An exception or the return value ``False`` means
            that the run was not complete.
    """
    with app.app_context():
        last_success: datetime | None = None
        try:
            # A connection of its own: the lock lives until this transaction
            # ends, while the job commits on its own sessions.
            with db.engine.connect() as lock_connection:
                if not lock_connection.execute(_TRY_LOCK, {"job_id": job_id}).scalar():
                    return
                last_success = _read_last_success(job_id)
                if _is_recent(last_success):
                    return
                completed = job(app) is not False
                if completed:
                    AppSetting.set_int(last_success_key(job_id), int(datetime.now(UTC).timestamp()))
        except Exception:
            db.session.rollback()
            logger.exception("Daily job failed", extra=_log_fields(job_id, last_success))
            return
        if completed:
            logger.info("Daily job succeeded", extra=_log_fields(job_id, last_success))
        else:
            logger.error("Daily job incomplete", extra=_log_fields(job_id, last_success))


def _read_last_success(job_id: str) -> datetime | None:
    seconds = AppSetting.get_int(last_success_key(job_id), default=0)
    db.session.rollback()  # no open read transaction while the job runs
    return datetime.fromtimestamp(seconds, UTC) if seconds else None


def _is_recent(last_success: datetime | None) -> bool:
    # A time in the future (clock was wrong) does not count as recent.
    return last_success is not None and timedelta(0) <= datetime.now(UTC) - last_success < MIN_INTERVAL


def _log_fields(job_id: str, last_success: datetime | None) -> dict[str, str | None]:
    """Return the log fields; ``last_success`` is the last success before this run."""
    return {"job_id": job_id, "last_success": last_success.isoformat() if last_success else None}
