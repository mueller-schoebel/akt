"""Count people past a retention period with aggregate queries only.

The super admin must not read single rows of an organization (see
``organization_stats_service``), so the platform preview cannot use
``find_candidates``. Here the database groups the people by their last activity
and only dates and counts leave it. ``retention_counts_test`` compares both, so
a change to the candidate rule must be made in both places.
"""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.retention_candidates import (
    ANONYMIZED_PLACEHOLDER,
    open_prize_customers,
)
from app.features.membership.organization.domain.retention_policy import is_expired
from app.features.tombola.item.domain.item_model import Item


def _last_activity(model: Any, person_id: Any, year: Any) -> Any:
    """SQL for the later of the last season's end and the last record change."""
    last_year = (
        select(func.max(year)).where(person_id == model.id).correlate(model).scalar_subquery()
    )
    # GREATEST ignores NULLs in Postgres, as the candidate search does.
    return func.greatest(func.make_date(last_year, 12, 31), cast(model.updated_at, Date))


def count_due(
    session: Session, customer_months: int, donor_months: int, today: date | None = None
) -> tuple[int, int, int]:
    """Count the people ``find_candidates`` would find.

    Args:
        session: Session bound to the organization's schema.
        customer_months: Customer retention (0 = never).
        donor_months: Donor retention (0 = never).
        today: Reference date; defaults to today (UTC).

    Returns:
        Customers due, donors due, and expired customers spared (open prize).
    """
    today = today or datetime.now(UTC).date()
    customers = donors = spared = 0
    if customer_months:
        activity = _last_activity(Customer, WinningNumber.customer_id, WinningNumber.year)
        blocked = Customer.id.in_(open_prize_customers(session))
        groups = (
            session.query(activity, blocked, func.count())
            .filter(Customer.first_name != ANONYMIZED_PLACEHOLDER)
            .group_by(activity, blocked)
        )
        for day, has_open_prize, number in groups:
            if day is None or not is_expired(day, customer_months, today):
                continue
            if has_open_prize:
                spared += number
            else:
                customers += number
    if donor_months:
        activity = _last_activity(Donator, Item.donator_id, Item.year)
        donor_groups = (
            session.query(activity, func.count())
            .filter(Donator.name != ANONYMIZED_PLACEHOLDER)
            .group_by(activity)
        )
        donors = sum(
            number
            for day, number in donor_groups
            if day is not None and is_expired(day, donor_months, today)
        )
    return customers, donors, spared
