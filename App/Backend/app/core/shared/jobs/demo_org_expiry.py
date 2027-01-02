"""In-process scheduled job: hard-delete demo organizations past their lifetime.

Runs inside APScheduler's BackgroundScheduler (registered in
app/__init__.py's create_app()) — polling every 5 minutes to catch
expiries promptly (AT-169). Each gunicorn worker runs its own instance of
this job on its own schedule; job_lock lets one of them work at a time, the
others skip the run.

The lifetime itself is a Super-Admin-configurable setting (AT-215,
``demo_org_lifetime_minutes`` on ``AppSetting``, default 60 minutes — the
prior hardcoded 1h). The job still only polls every 5 minutes, so a very
short configured lifetime can leave a demo org live up to ~5 extra minutes
past its nominal expiry.

This job only touches orgs where is_demo=True AND deleted_at IS NULL.
A manually soft-deleted demo org (Super-Admin deletion via AT-151's
existing path) is invisible to this query and remains handled entirely
by AT-151's separate 30-day org_retention job — the two paths never
race against each other.
"""

from datetime import UTC, datetime, timedelta

from flask import Flask

from app.core.shared.jobs.job_lock import job_lock
from app.core.shared.jobs.org_hard_delete import hard_delete_each
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.organization_model import (
    Organization,
)

DEFAULT_DEMO_ORG_LIFETIME_MINUTES = 60


def run_expire_demo_org(app: Flask) -> None:
    """Hard-delete the active demo org once it's past its configured lifetime.

    Only ever touches an org where is_demo=True AND deleted_at IS NULL —
    a manually soft-deleted demo org (Super-Admin deletion, AT-151's
    existing lifecycle) is invisible to this query and handled entirely
    by the existing 30-day org_retention job instead; the two paths never
    race against each other. A failing organization is logged and retried on
    the next run.

    Args:
        app: The Flask application (needed for an app context — this runs
            outside any request).
    """
    with app.app_context(), job_lock("expire_demo_org") as acquired:
        if not acquired:
            return
        lifetime_minutes = AppSetting.get_int(
            "demo_org_lifetime_minutes", default=DEFAULT_DEMO_ORG_LIFETIME_MINUTES
        )
        cutoff = datetime.now(UTC) - timedelta(minutes=lifetime_minutes)
        expired = Organization.query.filter(
            Organization.is_demo.is_(True),
            Organization.deleted_at.is_(None),
            Organization.created_at < cutoff,
        ).all()
        hard_delete_each(expired)
