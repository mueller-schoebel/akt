"""Tests for the scheduled deletion of full client IPs."""

import os
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from flask import Flask

from app.core.config.app_factory_jobs import register_background_jobs
from app.core.shared.jobs.client_ip_log_retention import run_purge_client_ip_logs


def test_job_deletes_expired_files_and_keeps_recent_ones(tmp_path):
    now = datetime.now(UTC)
    old = tmp_path / f"client-ip-{now - timedelta(days=7):%Y-%m-%dT%H}.jsonl"
    recent = tmp_path / f"client-ip-{now - timedelta(days=1):%Y-%m-%dT%H}.jsonl"
    old.touch()
    recent.touch()
    app = Flask(__name__)
    app.config["CLIENT_IP_LOG_DIR"] = str(tmp_path)

    run_purge_client_ip_logs(app)

    assert not old.exists()
    assert recent.exists()


def test_job_without_directory_does_nothing():
    app = Flask(__name__)
    app.config["CLIENT_IP_LOG_DIR"] = ""
    run_purge_client_ip_logs(app)


def test_job_runs_hourly_and_directly_after_start(app):
    """An interval job alone would first run an hour after each restart."""
    with (
        patch("apscheduler.schedulers.background.BackgroundScheduler") as scheduler_class,
        patch.dict(os.environ, {"WERKZEUG_RUN_MAIN": "true"}),
    ):
        register_background_jobs(app, "production")

    calls = scheduler_class.return_value.add_job.call_args_list
    [job] = [call for call in calls if call.kwargs["id"] == "purge_client_ip_logs"]
    assert job.args[1] == "interval"
    assert job.kwargs["hours"] == 1
    assert abs(job.kwargs["next_run_time"] - datetime.now(UTC)) < timedelta(minutes=1)
