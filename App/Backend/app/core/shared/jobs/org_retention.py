"""In-process scheduled job: permanently delete organizations past retention.

Deletes organizations past their 30-day soft-delete retention window.
Runs inside APScheduler's BackgroundScheduler (registered in
app/__init__.py's create_app()) — the same in-process-scheduler mechanism
AT-152's demo-org 24h expiry will also use. Each gunicorn worker runs its
own instance of this job on its own schedule; job_lock lets one of them work
at a time, the others skip the run.
"""

from flask import Flask

from app.core.shared.jobs.job_lock import job_lock
from app.core.shared.jobs.org_hard_delete import hard_delete_each
from app.features.membership.organization.domain.organization_deletion_service import (
    OrganizationDeletionService,
)


def run_hard_delete_expired_organizations(app: Flask) -> None:
    """Hard-delete every organization whose 30-day retention window has elapsed.

    A failing organization is logged and retried on the next run.

    Args:
        app: The Flask application (needed for an app context — this runs
            outside any request).
    """
    with app.app_context(), job_lock("hard_delete_expired_organizations") as acquired:
        if acquired:
            hard_delete_each(OrganizationDeletionService.find_organizations_pending_hard_delete())
