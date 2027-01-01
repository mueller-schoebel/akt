"""Apply the customer/donor retention policy per organization (AT-208)."""

import logging
import uuid
from datetime import date

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_candidates import (
    find_candidates,
)
from app.features.membership.organization.domain.retention_execution import (
    RetentionResult,
    execute_retention,
    preview_retention,
)
from app.features.membership.organization.domain.retention_lock import (
    lock_candidates,
)
from app.features.membership.organization.domain.retention_policy import (
    effective_months,
)

__all__ = ["RetentionResult", "RetentionService"]

audit_logger = logging.getLogger("retention.audit")


class RetentionService:
    """Preview and apply the retention policy."""

    @staticmethod
    def run_for_org(
        organization_id: uuid.UUID, execute: bool = False, today: date | None = None
    ) -> RetentionResult:
        """Count (dry run) or anonymize expired customers and donors of one org.

        An executed run commits the org schema and the shared portal tables
        in a fixed order (see ``execute_retention``) so it can be safely re-run after
        a failure; an audit log line (ids only, never personal data) is
        written for executed runs.

        Args:
            organization_id: The organization's UUID.
            execute: False only counts, True anonymizes and commits.
            today: Reference date (tests); defaults to today (UTC).

        Returns:
            The counts and whether data was changed.

        Raises:
            NotFoundError: If the organization does not exist.
        """
        organization = db.session.get(Organization, organization_id)
        if organization is None:
            raise NotFoundError(
                "Organization not found", error_code="organization.not_found"
            )
        customer_months, donor_months = effective_months(organization)
        session = get_org_session(organization_id)
        try:
            found = find_candidates(session, customer_months, donor_months, today)
            if execute:
                found = lock_candidates(session, found, customer_months, donor_months, today)
                return execute_retention(
                    session, organization_id, found, customer_months, donor_months
                )
            return preview_retention(session, organization_id, found)
        except Exception:
            session.rollback()
            db.session.rollback()
            raise
        finally:
            session.close()

    @staticmethod
    def run_all(
        execute: bool = False,
        today: date | None = None,
        failed: list[uuid.UUID] | None = None,
    ) -> list[RetentionResult]:
        """Run for every active, non-demo organization.

        Soft-deleted organizations are skipped (the org-retention job deletes
        them) and demo organizations too (the demo expiry job removes them).
        A failure in one organization is logged and does not stop the rest.

        Args:
            execute: False only counts, True anonymizes.
            today: Reference date (tests).
            failed: Optional list that receives the id of every organization
                whose run raised, so callers can report an incomplete run.

        Returns:
            One result per successfully processed organization.
        """
        results = []
        # Ids, not objects: every commit or rollback below expires loaded objects, and
        # reading one again fails if its organization was deleted in the meantime.
        organizations = db.session.query(Organization.id).filter(
            Organization.deleted_at.is_(None), Organization.is_demo.is_(False)
        )
        for organization_id in [row[0] for row in organizations]:
            try:
                results.append(
                    RetentionService.run_for_org(organization_id, execute, today)
                )
            except Exception:
                db.session.rollback()  # a failed transaction would fail every later organization
                if failed is not None:
                    failed.append(organization_id)
                audit_logger.exception(
                    "retention failed for one org",
                    extra={"organization_id": str(organization_id)},
                )
        return results

    @staticmethod
    def set_overrides(
        organization_id: uuid.UUID,
        customer_months: int | None,
        donor_months: int | None,
    ) -> Organization:
        """Persist an organization's retention overrides.

        Args:
            organization_id: The organization's UUID.
            customer_months: Validated months, 0 = never, None = platform default.
            donor_months: Same, for donors.

        Returns:
            The updated Organization.

        Raises:
            NotFoundError: If the organization does not exist.
        """
        organization = db.session.get(Organization, organization_id)
        if organization is None:
            raise NotFoundError(
                "Organization not found", error_code="organization.not_found"
            )
        organization.customer_retention_months = customer_months
        organization.donor_retention_months = donor_months
        db.session.commit()
        return organization
