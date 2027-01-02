"""Background-job registration, split out of app_factory_helpers.py to keep it under 200 lines."""

import os
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from flask import Flask

# CLI commands (``flask db upgrade`` and others) build the app and start the
# scheduler too; the delay keeps the daily jobs out of these short processes.
DAILY_JOB_START_DELAY = timedelta(minutes=5)


def daily_jobs() -> dict[str, Callable[[Flask], bool | None]]:
    """Return the jobs that run about once a day, by scheduler id (see ``run_daily_job``)."""
    from app.core.shared.jobs.apply_retention import run_apply_retention
    from app.core.shared.jobs.pii_retention import run_purge_stale_pii
    from app.core.shared.jobs.token_cleanup import run_purge_expired_tokens
    from app.features.membership.organization.domain.usage_event_service import (
        UsageEventService,
    )

    return {
        "apply_retention": run_apply_retention,
        "purge_expired_tokens": run_purge_expired_tokens,
        "purge_expired_usage_events": UsageEventService.purge_expired,
        "purge_stale_pii": run_purge_stale_pii,
    }


def register_background_jobs(app: Flask, config_name: str | None) -> None:
    """Start the in-process APScheduler jobs (AT-151), guarded for tests/reloader.

    In-process scheduled hard-delete of soft-deleted organizations past
    their 30-day retention window, demo-org 24h expiry, the HAP-28
    push-notification trigger, the DSGVO-17-01 PII retention purge,
    the DSGVO-17-02 stale export-file purge, the removal of expired token
    records, the customer and donor retention run (counts only unless
    ``RETENTION_EXECUTE`` is set), and the deletion of files with full client
    IPs. The jobs from
    ``daily_jobs`` are checked every hour and run when their last success is a
    day old (see ``run_daily_job``).
    Guarded against:
    - test config: pytest constructs the app many times per session; a
      real background thread per app-construction would leak threads and
      could race against test schema drops.
    - Flask's debug reloader: ``flask run --debug`` spawns a watcher
      process AND a worker process; without this check the watcher
      process would also start a scheduler that never actually serves
      requests, doubling job execution during local dev.

    Args:
        app: The Flask application instance the jobs run against.
        config_name: The active config name (``"testing"`` skips scheduling).
    """
    if config_name == "testing" or (
        app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true"
    ):
        return

    from apscheduler.schedulers.background import BackgroundScheduler

    from app.features.membership.customer_account.domain.push_endpoint_policy import (
        log_effective_push_hosts,
    )

    with app.app_context():
        log_effective_push_hosts()  # #993: which push hosts the sender may POST to

    from app.core.shared.jobs.client_ip_log_retention import run_purge_client_ip_logs
    from app.core.shared.jobs.daily_job import run_daily_job
    from app.core.shared.jobs.demo_org_expiry import run_expire_demo_org
    from app.core.shared.jobs.export_cleanup import run_purge_stale_export_files
    from app.core.shared.jobs.notification_trigger import (
        run_check_and_send_notifications,
    )
    from app.core.shared.jobs.org_retention import (
        run_hard_delete_expired_organizations,
    )

    scheduler = BackgroundScheduler()
    for job_id, job in daily_jobs().items():
        scheduler.add_job(
            lambda job_id=job_id, job=job: run_daily_job(app, job_id, job),
            "interval",
            hours=1,
            next_run_time=datetime.now(UTC) + DAILY_JOB_START_DELAY,
            misfire_grace_time=None,  # a late check still runs,
            coalesce=True,  # but only once, however many were missed
            id=job_id,
        )
    scheduler.add_job(
        lambda: run_hard_delete_expired_organizations(app),
        "interval",
        hours=1,
        id="hard_delete_expired_organizations",
    )
    scheduler.add_job(
        lambda: run_expire_demo_org(app),
        "interval",
        minutes=5,
        id="expire_demo_org",
    )
    scheduler.add_job(
        lambda: run_check_and_send_notifications(app),
        "interval",
        minutes=1,
        id="check_and_send_notifications",
    )
    scheduler.add_job(
        lambda: run_purge_stale_export_files(app),
        "interval",
        hours=1,
        id="purge_stale_export_files",
    )
    scheduler.add_job(
        lambda: run_purge_client_ip_logs(app),
        "interval",
        hours=1,
        next_run_time=datetime.now(UTC),  # also right after a start, however often that is
        id="purge_client_ip_logs",
    )
    scheduler.start()
