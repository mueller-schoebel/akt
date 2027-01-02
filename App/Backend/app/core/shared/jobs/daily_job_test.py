"""Tests for the daily-job wrapper: due check, worker lock and success record."""

import logging
import os
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from app import db
from app.core.anonymize.config import APP_SETTINGS_ALLOWLIST
from app.core.config.app_factory_jobs import daily_jobs, register_background_jobs
from app.core.shared.jobs import daily_job
from app.core.shared.jobs.daily_job import (
    last_attempt_key,
    last_success_key,
    run_daily_job,
)
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.tombola.draw.domain.pii_retention_service import PiiRetentionService

JOB_ID = "test_job"


class _Job:
    """Counts its runs and returns (or raises) a fixed outcome."""

    def __init__(self, outcome: bool | Exception | None = None) -> None:
        self.runs = 0
        self.outcome = outcome

    def __call__(self, _app) -> bool | None:
        self.runs += 1
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def _stored(key: str) -> datetime | None:
    db.session.rollback()
    db.session.expire_all()
    value = AppSetting.get_int(key, default=0)
    return datetime.fromtimestamp(value, UTC) if value else None


def _record(key: str, age: timedelta) -> None:
    AppSetting.set_int(key, int((datetime.now(UTC) - age).timestamp()))


def test_first_run_records_the_success(app, caplog):
    job = _Job()

    with caplog.at_level(logging.INFO, logger=daily_job.logger.name):
        run_daily_job(app, JOB_ID, job)

    assert job.runs == 1
    assert abs(_stored(last_success_key(JOB_ID)) - datetime.now(UTC)) < timedelta(minutes=1)
    assert [r.job_id for r in caplog.records if r.levelno == logging.INFO] == [JOB_ID]


@pytest.mark.parametrize(
    ("age", "expected_runs"),
    [
        (timedelta(hours=1), 0),
        (timedelta(hours=22), 0),
        (timedelta(hours=24), 1),
        (timedelta(days=9), 1),
        (timedelta(days=-2), 1),  # a record in the future must not block the job
    ],
)
def test_runs_only_when_the_last_success_is_a_day_old(app, age, expected_runs):
    _record(last_success_key(JOB_ID), age)
    job = _Job()

    run_daily_job(app, JOB_ID, job)

    assert job.runs == expected_runs


@pytest.mark.parametrize("outcome", [RuntimeError("boom"), False])
def test_failed_run_keeps_the_old_record_and_is_retried_later(app, caplog, outcome):
    """Neither an exception nor an incomplete run counts as a success."""
    _record(last_success_key(JOB_ID), timedelta(days=3))
    before = _stored(last_success_key(JOB_ID))

    with caplog.at_level(logging.ERROR, logger=daily_job.logger.name):
        run_daily_job(app, JOB_ID, _Job(outcome))

    assert _stored(last_success_key(JOB_ID)) == before
    [record] = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert record.job_id == JOB_ID
    assert record.last_success == before.isoformat()

    retry = _Job()
    run_daily_job(app, JOB_ID, retry)
    assert retry.runs == 0  # e.g. the second worker, moments later

    _record(last_attempt_key(JOB_ID), timedelta(hours=1))
    run_daily_job(app, JOB_ID, retry)
    assert retry.runs == 1
    assert _stored(last_success_key(JOB_ID)) > before


def test_attempt_is_recorded_before_the_job_runs(app):
    """A process that dies during the job counts as an attempt as well."""
    seen = []

    run_daily_job(app, JOB_ID, lambda _app: seen.append(_stored(last_attempt_key(JOB_ID))))

    assert abs(seen[0] - datetime.now(UTC)) < timedelta(minutes=1)


def test_second_worker_skips_while_the_first_one_runs(app):
    second = _Job()
    first_runs = []

    def first(_app) -> None:
        first_runs.append(True)
        db.session.commit()  # a commit inside the job must not release the lock
        run_daily_job(app, JOB_ID, second)

    run_daily_job(app, JOB_ID, first)

    assert first_runs == [True]
    assert second.runs == 0


def test_lock_is_per_job(app):
    other = _Job()

    run_daily_job(app, JOB_ID, lambda _app: run_daily_job(app, "other_test_job", other))

    assert other.runs == 1


def _registered_jobs(app) -> dict:
    with (
        patch("apscheduler.schedulers.background.BackgroundScheduler") as scheduler_class,
        patch.dict(os.environ, {"WERKZEUG_RUN_MAIN": "true"}),
    ):
        register_background_jobs(app, "production")
    return {c.kwargs["id"]: c for c in scheduler_class.return_value.add_job.call_args_list}


def test_daily_jobs_are_checked_hourly_and_soon_after_start(app):
    """Soon, but not at once: CLI commands such as migrations build the app too."""
    jobs = _registered_jobs(app)

    assert set(daily_jobs()) == {
        "apply_retention",
        "purge_expired_tokens",
        "purge_expired_usage_events",
        "purge_stale_pii",
    }
    for job_id in daily_jobs():
        kwargs = jobs[job_id].kwargs
        assert kwargs["hours"] == 1
        assert kwargs["misfire_grace_time"] is None
        assert kwargs["coalesce"] is True
        delay = kwargs["next_run_time"] - datetime.now(UTC)
        assert timedelta(minutes=1) < delay <= timedelta(minutes=5)


def test_registered_daily_jobs_record_their_success(app):
    jobs = _registered_jobs(app)

    for job_id in daily_jobs():
        jobs[job_id].args[0]()

    db.session.expire_all()
    for job_id in daily_jobs():
        assert AppSetting.get_int(last_success_key(job_id), default=0) > 0


def test_purge_with_failed_orgs_is_not_recorded(app, test_organization, monkeypatch):
    def fail(_org_id):
        raise RuntimeError("boom")

    monkeypatch.setattr(PiiRetentionService, "purge_org", staticmethod(fail))

    _registered_jobs(app)["purge_stale_pii"].args[0]()

    db.session.expire_all()
    assert AppSetting.get_int(last_success_key("purge_stale_pii"), default=0) == 0


def test_anonymizer_knows_the_record_keys():
    """The anonymizer aborts on unknown app_settings keys."""
    keys = {key(job_id) for key in (last_attempt_key, last_success_key) for job_id in daily_jobs()}
    assert keys <= APP_SETTINGS_ALLOWLIST
