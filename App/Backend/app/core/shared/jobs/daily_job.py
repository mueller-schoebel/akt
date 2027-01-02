"""Run a job about once a day, however often the backend restarts.

An interval job's timer lives in memory and starts again with every process.
The scheduler therefore only asks every hour (and shortly after each start)
whether a job is due. The answer comes from ``app_settings``: the last
successful run must be about a day old and the last attempt about an hour. So a
failed run is retried by the next hourly check, not by every worker at once.

Each gunicorn worker has its own scheduler. ``job_lock`` lets one of them run the
job; the others skip it, because the lock is taken or because they then see the
recorded attempt.
"""

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from flask import Flask

from app import db
from app.core.shared.jobs.job_lock import job_lock
from app.features.membership.organization.domain.app_setting_model import AppSetting

logger = logging.getLogger(__name__)

# Both are a little shorter than a day and an hour, so that a check that comes
# slightly early does not push the run back by another hour.
MIN_INTERVAL = timedelta(hours=23)
RETRY_INTERVAL = timedelta(minutes=50)


def last_success_key(job_id: str) -> str:
    """Return the ``app_settings`` key that holds a job's last successful run.

    The anonymizer knows this key and the one of ``last_attempt_key``
    (``APP_SETTINGS_ALLOWLIST``); a new daily job needs both there.

    Args:
        job_id: The scheduler id of the job.

    Returns:
        The key; its value is the time of the run in Unix seconds (UTC).
    """
    return f"job_last_success_{job_id}"


def last_attempt_key(job_id: str) -> str:
    """Return the ``app_settings`` key that holds the start of a job's last run.

    Args:
        job_id: The scheduler id of the job.

    Returns:
        The key; its value is the start time in Unix seconds (UTC).
    """
    return f"job_last_attempt_{job_id}"


def run_daily_job(app: Flask, job_id: str, job: Callable[[Flask], bool | None]) -> None:
    """Run ``job`` if it is due and no other worker runs it.

    Args:
        app: The Flask application the job runs against.
        job_id: The scheduler id of the job.
        job: The job itself. An exception or the return value ``False`` means
            that the run was not complete.
    """
    with app.app_context():
        last_success: datetime | None = None
        try:
            with job_lock(job_id) as acquired:
                if not acquired:
                    return
                last_success = _read_time(last_success_key(job_id))
                last_attempt = _read_time(last_attempt_key(job_id))
                if _is_within(last_success, MIN_INTERVAL) or _is_within(last_attempt, RETRY_INTERVAL):
                    return
                _write_now(last_attempt_key(job_id))
                completed = job(app) is not False
                if completed:
                    _write_now(last_success_key(job_id))
        except Exception:
            db.session.rollback()
            logger.exception("Daily job failed", extra=_log_fields(job_id, last_success))
            return
        if completed:
            logger.info("Daily job succeeded", extra=_log_fields(job_id, last_success))
        else:
            logger.error("Daily job incomplete", extra=_log_fields(job_id, last_success))


def _read_time(key: str) -> datetime | None:
    seconds = AppSetting.get_int(key, default=0)
    db.session.rollback()  # no open read transaction while the job runs
    return datetime.fromtimestamp(seconds, UTC) if seconds else None


def _write_now(key: str) -> None:
    AppSetting.set_int(key, int(datetime.now(UTC).timestamp()))


def _is_within(moment: datetime | None, interval: timedelta) -> bool:
    # A time in the future (clock was wrong) does not count as recent.
    return moment is not None and timedelta(0) <= datetime.now(UTC) - moment < interval


def _log_fields(job_id: str, last_success: datetime | None) -> dict[str, str | None]:
    """Return the log fields; ``last_success`` is the last success before this run."""
    return {"job_id": job_id, "last_success": last_success.isoformat() if last_success else None}
