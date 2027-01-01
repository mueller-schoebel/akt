"""Hard-delete a batch of organizations so that one failure does not stop the rest.

Shared by the scheduled jobs org_retention.py and demo_org_expiry.py.
"""

import logging
import uuid
from collections.abc import Iterable

from app import db
from app.features.membership.organization.domain.organization_deletion_service import (
    OrganizationDeletionService,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)

logger = logging.getLogger(__name__)


def hard_delete_each(organizations: Iterable[Organization]) -> None:
    """Hard-delete every given organization; log failures and carry on.

    A failed organization keeps its row, so the next run of the job retries it.

    Args:
        organizations: The organizations to delete.
    """
    # Plain ids: every commit or rollback below expires the loaded rows, and
    # reloading one that another worker has deleted meanwhile would raise.
    organization_ids: list[uuid.UUID] = [organization.id for organization in organizations]
    failed = 0
    for organization_id in organization_ids:
        try:
            OrganizationDeletionService.hard_delete_organization(organization_id)
        except Exception:
            db.session.rollback()
            failed += 1
            logger.exception(
                "Scheduled hard delete failed for one org",
                extra={"organization_id": str(organization_id)},
            )
    if failed:
        logger.error(
            "Scheduled hard delete incomplete: %d of %d org(s) failed",
            failed,
            len(organization_ids),
        )
