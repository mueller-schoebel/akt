"""Read-only preview of new retention periods, before they are saved.

Unlike ``RetentionService`` there is no execute mode here, and no portal
accounts are looked up (that would open the schema of every other organization).
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_counts import count_due
from app.features.membership.organization.domain.retention_policy import (
    RETENTION_UNLIMITED,
    effective_months,
    is_shortened,
    platform_defaults,
)

logger = logging.getLogger(__name__)

Months = tuple[int, int]  # (customers, donors)


@dataclass
class ShortenedPeriod:
    """A period that gets shorter: ``customers`` or ``donors``, months before and after (0 = never)."""

    group: str
    old_months: int
    new_months: int


@dataclass
class RetentionPreview:
    """What the next retention run would do with new periods.

    All counts stay 0 if no period gets shorter.

    Attributes:
        periods: The periods that get shorter.
        customers: Customers due under the new periods.
        donators: Donors due under the new periods.
        additional_customers: Those of them who are not due under the old period.
        additional_donators: Same, for donors.
        customers_blocked_open_prize: Expired customers spared (open prize).
        organizations: Organizations with at least one person due.
        organizations_unchecked: Organizations missing in the counts because
            they could not be read.
    """

    periods: list[ShortenedPeriod] = field(default_factory=list)
    customers: int = 0
    donators: int = 0
    additional_customers: int = 0
    additional_donators: int = 0
    customers_blocked_open_prize: int = 0
    organizations: int = 0
    organizations_unchecked: int = 0

    @property
    def shortened(self) -> bool:
        """True if at least one period gets shorter."""
        return bool(self.periods)

    def to_dict(self) -> dict:
        """Return the part of the API response that both previews share."""
        return {
            "shortened": self.shortened,
            "periods": [vars(period) for period in self.periods],
            "affected_customers": self.customers,
            "affected_donors": self.donators,
            "additional_customers": self.additional_customers,
            "additional_donors": self.additional_donators,
            "spared_customers_open_prize": self.customers_blocked_open_prize,
        }


def next_run_date(now: datetime | None = None) -> date:
    """Return the date (UTC) the preview counts for.

    The daily run follows within about a day. Counting for today would show
    nobody on 31 December although a whole season is due that night.

    Args:
        now: Reference time (tests); defaults to now.

    Returns:
        The day after ``now``.
    """
    return ((now or datetime.now(UTC)) + timedelta(days=1)).date()


def _shortened_periods(old: Months, new: Months) -> list[ShortenedPeriod]:
    """List the periods that get shorter."""
    return [
        ShortenedPeriod(group, before, after)
        for group, before, after in zip(("customers", "donors"), old, new, strict=True)
        if is_shortened(before, after)
    ]


def _following_default(months: Months, own: list[int | None]) -> Months:
    """Replace a group with its own period by "never", so that it is not counted."""
    customer, donor = months
    return (
        customer if own[0] is None else RETENTION_UNLIMITED,
        donor if own[1] is None else RETENTION_UNLIMITED,
    )


def _add_counts(
    result: RetentionPreview, organization_id: uuid.UUID, old: Months, new: Months, today: date
) -> None:
    """Add one organization; closing the session ends its transaction without a commit."""
    session = get_org_session(organization_id)
    try:
        customers, donors, spared = count_due(session, *new, today)
        old_customers, old_donors, _ = count_due(session, *old, today)
    finally:
        session.close()
    result.customers += customers
    result.donators += donors
    result.additional_customers += max(0, customers - old_customers)
    result.additional_donators += max(0, donors - old_donors)
    result.customers_blocked_open_prize += spared
    result.organizations += bool(customers or donors)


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
        today: Reference date (tests); defaults to the next run.

    Returns:
        The comparison with the periods in force and the people due.

    Raises:
        NotFoundError: If the organization does not exist.
    """
    organization = db.session.get(Organization, organization_id)
    if organization is None:
        raise NotFoundError("Organization not found", error_code="organization.not_found")
    old = effective_months(organization)
    default_customer, default_donor = platform_defaults()
    new = (
        default_customer if customer_months is None else customer_months,
        default_donor if donor_months is None else donor_months,
    )
    result = RetentionPreview(_shortened_periods(old, new))
    if result.shortened and not organization.is_demo:  # the daily run skips demo organizations
        _add_counts(result, organization_id, old, new, today or next_run_date())
    return result


def preview_defaults(
    customer_months: int, donor_months: int, today: date | None = None
) -> RetentionPreview:
    """Preview new platform defaults across all organizations of the daily run.

    An organization's own period is not affected by the default, so the
    people it covers are not counted. Reads counts only, never single people.

    Args:
        customer_months: Validated months, 0 = never.
        donor_months: Same, for donors.
        today: Reference date (tests); defaults to the next run.

    Returns:
        The comparison with the stored defaults and the people due.
    """
    old = platform_defaults()
    new = (customer_months, donor_months)
    result = RetentionPreview(_shortened_periods(old, new))
    if not result.shortened:
        return result
    today = today or next_run_date()
    organizations = (
        db.session.query(
            Organization.id,
            Organization.customer_retention_months,
            Organization.donor_retention_months,
        )
        .filter(Organization.deleted_at.is_(None), Organization.is_demo.is_(False))
        .all()
    )
    for organization_id, *own in organizations:
        try:
            _add_counts(result, organization_id, _following_default(old, own), _following_default(new, own), today)
        except Exception:
            result.organizations_unchecked += 1
            logger.exception(
                "retention preview failed for one org",
                extra={"organization_id": str(organization_id)},
            )
    return result
