"""Tests for the daily removal of expired token records."""

import logging
from datetime import UTC, datetime, timedelta

import pytest
from flask import current_app

from app import db
from app.core.config.app_factory_jobs import daily_jobs
from app.core.config.constants import TOKEN_TYPE_FAMILY
from app.core.shared.jobs import daily_job
from app.core.shared.jobs.daily_job import last_success_key, run_daily_job
from app.core.shared.utils.cleanup import cleanup_expired_tokens
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.organization.domain.app_setting_model import AppSetting

JOB_ID = "purge_expired_tokens"


def _add(jti: str, expires_in: timedelta, token_type: str = "refresh") -> None:
    db.session.add(TokenBlacklist(jti=jti, token_type=token_type, expires_at=datetime.now(UTC) + expires_in))
    db.session.commit()


def _run() -> None:
    run_daily_job(current_app._get_current_object(), JOB_ID, daily_jobs()[JOB_ID])
    db.session.rollback()
    db.session.expire_all()


def _success_recorded() -> bool:
    return AppSetting.get_int(last_success_key(JOB_ID), default=0) > 0


def test_removes_expired_records_and_keeps_the_others(app):
    """A family marker that has not expired still revokes the tokens of its family."""
    _add("expired-token", -timedelta(days=1, minutes=1))
    _add("expired-family", -timedelta(days=30), TOKEN_TYPE_FAMILY)
    _add("valid-token", timedelta(minutes=5))
    _add("valid-family", timedelta(days=7), TOKEN_TYPE_FAMILY)

    _run()

    assert {row.jti for row in TokenBlacklist.query.all()} == {"valid-token", "valid-family"}
    assert TokenBlacklist.is_revoked("another-token", "valid-family")
    assert _success_recorded()


def test_keeps_records_that_expired_less_than_a_day_ago(app):
    """A late token of a revoked family can outlive the family marker by a moment."""
    _add("just-expired-token", -timedelta(minutes=1))
    _add("just-expired-family", -timedelta(hours=23), TOKEN_TYPE_FAMILY)

    _run()

    assert {row.jti for row in TokenBlacklist.query.all()} == {"just-expired-token", "just-expired-family"}
    assert _success_recorded()


def test_failed_run_is_logged_and_not_recorded(app, monkeypatch, caplog):
    """The next hourly check can then try again."""
    _add("expired-token", -timedelta(days=2))

    def fail() -> int:
        raise RuntimeError("boom")

    monkeypatch.setattr("app.core.shared.jobs.token_cleanup.cleanup_expired_tokens", fail)

    with caplog.at_level(logging.ERROR, logger=daily_job.logger.name):
        _run()

    assert [r.job_id for r in caplog.records if r.levelno == logging.ERROR] == [JOB_ID]
    assert TokenBlacklist.is_jti_blacklisted("expired-token")
    assert not _success_recorded()


@pytest.mark.parametrize("zone", ["America/New_York", "Europe/Berlin"])
def test_cutoff_is_independent_of_the_session_time_zone(app, zone):
    """Expiry times are stored in the time zone of the database session; the cutoff must be too."""
    db.session.execute(db.text(f"SET LOCAL TIME ZONE '{zone}'"))
    cutoff = datetime.now(UTC) - timedelta(days=1)
    for jti, expires_at in (("old", cutoff - timedelta(minutes=1)), ("recent", cutoff + timedelta(minutes=5))):
        db.session.add(TokenBlacklist(jti=jti, token_type="refresh", expires_at=expires_at))
    db.session.flush()

    assert cleanup_expired_tokens() == 1

    assert [row.jti for row in TokenBlacklist.query.all()] == ["recent"]
