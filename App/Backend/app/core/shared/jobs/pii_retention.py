"""In-process scheduled job: purge stale PII past its retention window (DSGVO-17-01).

Runs inside APScheduler's BackgroundScheduler (registered in
app/__init__.py's create_app()), same mechanism as org_retention.py/
demo_org_expiry.py/notification_trigger.py.
"""

import logging

from flask import Flask

from app.features.tombola.draw.domain.pii_retention_service import PiiRetentionService

logger = logging.getLogger(__name__)


def run_purge_stale_pii(app: Flask) -> bool:
    """Purge every org's expired address snapshots and change proposals.

    Args:
        app: The Flask application (needed for an app context — this runs
            outside any request).

    Returns:
        True if every org was purged, False if at least one failed.
    """
    with app.app_context():
        totals = PiiRetentionService.purge_all_orgs()
        if totals["orgs_failed"]:
            logger.error(
                "PII retention purge incomplete: %d org(s) failed",
                totals["orgs_failed"],
            )
        return not totals["orgs_failed"]
