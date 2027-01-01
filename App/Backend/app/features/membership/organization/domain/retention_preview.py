"""Read-only preview of new retention periods, before they are saved.

Unlike ``RetentionService`` there is no execute mode here, and no portal
accounts are looked up (that would open the schema of every other organization).
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import date

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_candidates import (
    find_candidates,
)
from app.features.membership.organization.domain.retention_counts import count_due
from app.features.membership.organization.domain.retention_policy import (
    RETENTION_UNLIMITED,
    effective_months,
    is_shortened,
    platform_defaults,
)

logger = logging.getLogger(__name__)


@dataclass
class RetentionPreview:
    """What a retention run would do with new periods.

    Attributes:
        shortened: True if at least one period gets shorter.
        customers: Customers due under the new periods (not only the additional ones).
        donators: Donors due under the new periods.
        customers_blocked_open_prize: Expired customers spared (open prize).
        organizations: Organizations with at least one person due.
        organizations_unchecked: Organizations missing in the counts because
            they could not be read.
    """

    shortened: bool
    customers: int = 0
    donators: int = 0
    customers_blocked_open_prize: int = 0
    organizations: int = 0
    organizations_unchecked: int = 0


def preview_overrides(
    organization_id: uuid.UUID,
    customer_months: int | None,
    donor_months: int | None,
    today: date | None = None,
) -> RetentionPreview:
    """Preview new retention periods of one organization.

    Args:
        organization_id: The organization's UUID.
        customer_months: Validated months, 0 = never, None = platform default.
        donor_months: Same, for donors.
        today: Reference date (tests); defaults to today (UTC).

    Returns:
        The comparison with the periods in force and the people due.

    Raises:
        NotFoundError: If the organization does not exist.
    """
    organization = db.session.get(Organization, organization_id)
    if organization is None:
        raise NotFoundError("Organization not found", error_code="organization.not_found")
    old_customer, old_donor = effective_months(organization)
    default_customer, default_donor = platform_defaults()
    customer = default_customer if customer_months is None else customer_months
    donor = default_donor if donor_months is None else donor_months
    session = get_org_session(organization_id)
    try:
        found = find_candidates(session, customer, donor, today)
    finally:
        session.close()
    return RetentionPreview(
        is_shortened(old_customer, customer) or is_shortened(old_donor, donor),
        len(found.customer_ids),
        len(found.donator_ids),
        found.customers_blocked_open_prize,
    )


def preview_defaults(
    customer_months: int, donor_months: int, today: date | None = None
) -> RetentionPreview:
    """Preview new platform defaults across all organizations of the daily run.

    An organization's own period is not affected by the default, so the
    people it covers are not counted. Reads counts only, never single people.

    Args:
        customer_months: Validated months, 0 = never.
        donor_months: Same, for donors.
        today: Reference date (tests); defaults to today (UTC).

    Returns:
        The comparison with the stored defaults and the people due.
    """
    old_customer, old_donor = platform_defaults()
    result = RetentionPreview(
        is_shortened(old_customer, customer_months) or is_shortened(old_donor, donor_months)
    )
    organizations = (
        db.session.query(
            Organization.id,
            Organization.customer_retention_months,
            Organization.donor_retention_months,
        )
        .filter(Organization.deleted_at.is_(None), Organization.is_demo.is_(False))
        .all()
    )
    for organization_id, own_customer, own_donor in organizations:
        # RETENTION_UNLIMITED makes the search skip a group with its own period.
        customer = customer_months if own_customer is None else RETENTION_UNLIMITED
        donor = donor_months if own_donor is None else RETENTION_UNLIMITED
        try:
            session = get_org_session(organization_id)
            try:
                customers, donors, spared = count_due(session, customer, donor, today)
            finally:
                session.close()
        except Exception:
            result.organizations_unchecked += 1
            logger.exception(
                "retention preview failed for one org",
                extra={"organization_id": str(organization_id)},
            )
            continue
        result.customers += customers
        result.donators += donors
        result.customers_blocked_open_prize += spared
        result.organizations += bool(customers or donors)
    return result
