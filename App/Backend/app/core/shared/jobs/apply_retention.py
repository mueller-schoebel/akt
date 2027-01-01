"""Scheduled job: the daily retention run for customers and donors (see ``daily_jobs``).

The run of ``flask apply-retention`` for every organization. It only counts
(dry run) unless ``RETENTION_EXECUTE=true`` is set, because anonymizing cannot
be undone. Operator steps: Docs/documentation/ops/security/scheduled-retention.md.
"""

import logging
import uuid

from flask import Flask

from app.features.membership.organization.domain.retention_service import (
    RetentionService,
)

logger = logging.getLogger(__name__)


def run_apply_retention(app: Flask) -> bool:
    """Count or anonymize the expired customers and donors of every organization.

    Logs one line per organization with counts only, as a warning if accounts
    could not be checked or logo files could not be deleted. A real run also writes the
    ``retention.audit`` events of the CLI command.

    Args:
        app: The Flask application (needed for an app context, since this runs
            outside any request).

    Returns:
        True if every organization was processed, False if at least one failed.
    """
    with app.app_context():
        execute = app.config.get("RETENTION_EXECUTE") is True
        mode = "execute" if execute else "dry-run"
        failed: list[uuid.UUID] = []
        for result in RetentionService.run_all(execute=execute, failed=failed):
            unfinished = result.portal_accounts_unchecked or result.logo_files_failed
            logger.log(
                logging.WARNING if unfinished else logging.INFO,
                "Retention run",
                extra={
                    "mode": mode,
                    "organization_id": str(result.organization_id),
                    "customers": result.customers,
                    "donators": result.donators,
                    "customers_blocked_open_prize": result.customers_blocked_open_prize,
                    "portal_links_removed": result.portal_links_removed,
                    "portal_accounts_deleted": result.portal_accounts_deleted,
                    "portal_accounts_unchecked": result.portal_accounts_unchecked,
                    "logo_files_failed": result.logo_files_failed,
                },
            )
        if failed:
            logger.error("Retention run incomplete", extra={"mode": mode, "failed_organizations": len(failed)})
        return not failed
