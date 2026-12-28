"""Purges stale PII per org: address_snapshot and pending_contact_change (DSGVO-17-01).

address_snapshot (frozen shipping address on a DrawAssignment) and
pending_contact_change (an unresolved self-service name/address proposal
on a Customer) are the two retention-sensitive PII fields flagged by the
DSGVO concept review with no defined deletion rule. Both are scrubbed —
not the surrounding row deleted — 180 days after the anchor event, so the
draw/tax audit trail (DrawAssignment itself, Customer itself) stays
intact for HAP-50's already-established retention exception (GDPR Art.
17(3)(b)); only the specific PII field is cleared.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult

logger = logging.getLogger(__name__)

RETENTION_DAYS = 180


class PiiRetentionService:
    """Scrubs address_snapshot / pending_contact_change past their 180-day retention window."""

    @staticmethod
    def purge_org(org_id: uuid.UUID) -> dict[str, int]:
        """Clear expired address_snapshot and pending_contact_change data in one org.

        Args:
            org_id: The organization's UUID.

        Returns:
            `{"address_snapshots_cleared": int, "pending_contact_changes_cleared": int}`.
        """
        session = get_org_session(org_id)
        try:
            cutoff = datetime.now(UTC) - timedelta(days=RETENTION_DAYS)
            cutoff_naive = cutoff.replace(tzinfo=None)

            stale_draw_results = session.query(DrawResult.id).filter(
                DrawResult.draw_at < cutoff_naive
            )
            address_count = (
                session.query(DrawAssignment)
                .filter(
                    DrawAssignment.address_snapshot.isnot(None),
                    DrawAssignment.draw_result_id.in_(stale_draw_results),
                )
                .update({"address_snapshot": None}, synchronize_session=False)
            )

            contact_count = 0
            for customer in session.query(Customer).filter(
                Customer.pending_contact_change.isnot(None)
            ):
                requested_at_raw = customer.pending_contact_change.get("requested_at")
                if not requested_at_raw:
                    logger.warning(
                        "pending_contact_change has no requested_at — cannot age it out",
                        extra={"customer_id": str(customer.id)},
                    )
                    continue
                try:
                    requested_at = datetime.fromisoformat(requested_at_raw)
                except ValueError:
                    logger.warning(
                        "pending_contact_change has a malformed requested_at — cannot age it out",
                        extra={"customer_id": str(customer.id)},
                    )
                    continue
                # A naive value predates any code path that would write one
                # with an explicit offset — treat it as UTC (this codebase's
                # convention, see datetime-timezone-best-practices) rather
                # than crashing the whole org's purge on the tz-aware `cutoff`
                # comparison below.
                if requested_at.tzinfo is None:
                    requested_at = requested_at.replace(tzinfo=UTC)
                if requested_at < cutoff:
                    customer.pending_contact_change = None
                    contact_count += 1

            session.commit()
            return {
                "address_snapshots_cleared": address_count,
                "pending_contact_changes_cleared": contact_count,
            }
        finally:
            session.close()

    @staticmethod
    def purge_all_orgs() -> dict[str, int]:
        """Run `purge_org` for every active organization.

        A failure purging one org is logged and skipped rather than
        aborting the rest, mirroring
        `NotificationTriggerService.check_and_notify_all_orgs`.

        Returns:
            The summed counters across every org, plus ``orgs_failed``: the
            number of orgs whose purge raised. A non-zero ``orgs_failed``
            means the purge is incomplete and must be visible to operators.
        """
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        totals = {
            "address_snapshots_cleared": 0,
            "pending_contact_changes_cleared": 0,
            "orgs_failed": 0,
        }
        organizations = Organization.query.filter(Organization.deleted_at.is_(None)).all()
        for organization in organizations:
            try:
                result = PiiRetentionService.purge_org(organization.id)
                totals["address_snapshots_cleared"] += result["address_snapshots_cleared"]
                totals["pending_contact_changes_cleared"] += result[
                    "pending_contact_changes_cleared"
                ]
            except Exception:
                totals["orgs_failed"] += 1
                logger.exception(
                    "PII retention purge failed for one org",
                    extra={"organization_id": str(organization.id)},
                )
        return totals
