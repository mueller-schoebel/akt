"""Purges stale PII per org past its 180-day retention window (DSGVO-17-01).

Covered fields:

- ``DrawAssignment.address_snapshot`` (frozen shipping address), aged by the
  draw date.
- ``DrawAssignment.pending_change_request`` and
  ``Customer.pending_contact_change`` (unresolved self-service proposals),
  aged by their own ``requested_at``.

Only the field is cleared, never the surrounding row, so the draw/tax audit
trail (DrawAssignment itself, Customer itself) stays intact for HAP-50's
already-established retention exception (GDPR Art. 17(3)(b)).
"""

import logging
import uuid
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta

from sqlalchemy import null

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult

logger = logging.getLogger(__name__)

RETENTION_DAYS = 180


def _clear_expired_requests(
    rows: Iterable[Customer | DrawAssignment],
    column: str,
    cutoff: datetime,
) -> int:
    """Clear a JSON proposal column on rows whose `requested_at` is before `cutoff`.

    Args:
        rows: Rows whose column is not SQL NULL (the caller commits).
        column: Name of the JSON column.
        cutoff: Timezone-aware limit; older proposals are cleared.

    Returns:
        The number of cleared rows.
    """
    count = 0
    for row in rows:
        request = getattr(row, column)
        # A resolved proposal was set to None through the ORM, which stores a
        # JSON `null`: it passes the IS NOT NULL filter but holds no value.
        if request is None:
            continue
        requested_at = _parse_requested_at(request.get("requested_at"))
        if requested_at is None:
            logger.warning(
                "%s has a missing or malformed requested_at — cannot age it out",
                column,
                extra={"table": row.__tablename__, "row_id": str(row.id)},
            )
            continue
        if requested_at < cutoff:
            setattr(row, column, null())
            count += 1
    return count


def _parse_requested_at(value: object) -> datetime | None:
    """Parse a stored ISO timestamp; a naive value counts as UTC.

    Args:
        value: The raw `requested_at` from the JSON column.

    Returns:
        A timezone-aware datetime, or None if the value is missing or malformed.
    """
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


class PiiRetentionService:
    """Scrubs address snapshots and open change proposals past the 180-day retention window."""

    @staticmethod
    def purge_org(org_id: uuid.UUID) -> dict[str, int]:
        """Clear expired address snapshots and change proposals in one org.

        Args:
            org_id: The organization's UUID.

        Returns:
            Number of cleared fields: `address_snapshots_cleared`,
            `pending_contact_changes_cleared` and
            `pending_change_requests_cleared`.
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
                .update({"address_snapshot": null()}, synchronize_session=False)
            )

            contact_count = _clear_expired_requests(
                session.query(Customer).filter(Customer.pending_contact_change.isnot(None)),
                "pending_contact_change",
                cutoff,
            )
            change_request_count = _clear_expired_requests(
                session.query(DrawAssignment).filter(
                    DrawAssignment.pending_change_request.isnot(None)
                ),
                "pending_change_request",
                cutoff,
            )

            session.commit()
            return {
                "address_snapshots_cleared": address_count,
                "pending_contact_changes_cleared": contact_count,
                "pending_change_requests_cleared": change_request_count,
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
            "pending_change_requests_cleared": 0,
            "orgs_failed": 0,
        }
        organizations = Organization.query.filter(Organization.deleted_at.is_(None)).all()
        for organization in organizations:
            try:
                result = PiiRetentionService.purge_org(organization.id)
                for counter, count in result.items():
                    totals[counter] += count
            except Exception:
                totals["orgs_failed"] += 1
                logger.exception(
                    "PII retention purge failed for one org",
                    extra={"organization_id": str(organization.id)},
                )
        return totals
