"""Find customers and donors whose retention period has elapsed (AT-208)."""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from sqlalchemy import func
from sqlalchemy.orm import Query, Session

from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.retention_policy import (
    is_expired,
    season_end,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import current_draw_ids
from app.features.tombola.item.domain.item_model import Item

ANONYMIZED_PLACEHOLDER = "[anonymisiert]"
# Assignment statuses that mean "prize not yet handed over".
OPEN_ASSIGNMENT_STATUSES = ("offen", "problem")


@dataclass
class RetentionCandidates:
    """Expired people of one organization.

    Attributes:
        customer_ids: Customers to anonymize.
        donator_ids: Donors to anonymize.
        customers_blocked_open_prize: Expired customers spared because a
            prize assigned to them is still open or in dispute.
    """

    customer_ids: list[int] = field(default_factory=list)
    donator_ids: list[int] = field(default_factory=list)
    customers_blocked_open_prize: int = 0


def _last_activity(season_year: int | None, updated_at: datetime | None) -> date | None:
    """Latest of the season end and the last record change."""
    dates = []
    if season_year is not None:
        dates.append(season_end(season_year))
    if updated_at is not None:
        dates.append(updated_at.date())
    return max(dates) if dates else None


def open_prize_customers(session: Session) -> Query:
    """Query the ids of customers with an open or disputed assignment in a year's current draw."""
    query: Query = (
        session.query(WinningNumber.customer_id)
        .join(
            DrawResult,
            (DrawResult.year == WinningNumber.year),
        )
        .join(
            DrawAssignment,
            (DrawAssignment.draw_result_id == DrawResult.id)
            & (DrawAssignment.winning_number == WinningNumber.number),
        )
        .filter(
            WinningNumber.customer_id.isnot(None),
            DrawAssignment.status.in_(OPEN_ASSIGNMENT_STATUSES),
            DrawResult.id.in_(current_draw_ids()),
        )
        .distinct()
    )
    return query


def _customer_ids_with_open_prize(session: Session) -> set[int]:
    """Load the ids of ``open_prize_customers``."""
    return {row[0] for row in open_prize_customers(session)}


def find_candidates(
    session: Session,
    customer_months: int,
    donor_months: int,
    today: date | None = None,
    only: RetentionCandidates | None = None,
) -> RetentionCandidates:
    """Collect expired, not yet anonymized customers and donors.

    A person's last activity is the later of the end of their last season
    (31 December of the newest winning-number / prize year) and the last
    change of their record. Already anonymized rows are skipped.

    Args:
        session: Session bound to the organization's schema.
        customer_months: Customer retention (0 = never).
        donor_months: Donor retention (0 = never).
        today: Reference date; defaults to today (UTC).
        only: Search only among the people of this earlier result.

    Returns:
        The ids to anonymize plus the number of customers spared because
        of an open prize.
    """
    today = today or datetime.now(UTC).date()
    result = RetentionCandidates()

    if customer_months:
        last_year = dict(
            session.query(WinningNumber.customer_id, func.max(WinningNumber.year))
            .filter(WinningNumber.customer_id.isnot(None))
            .group_by(WinningNumber.customer_id)
            .all()
        )
        blocked: set[int] | None = None
        customers = session.query(Customer).filter(
            Customer.first_name != ANONYMIZED_PLACEHOLDER
        )
        if only is not None:
            customers = customers.filter(Customer.id.in_(only.customer_ids))
        for customer in customers:
            activity = _last_activity(last_year.get(customer.id), customer.updated_at)
            if activity is None or not is_expired(activity, customer_months, today):
                continue
            if blocked is None:
                blocked = _customer_ids_with_open_prize(session)
            if customer.id in blocked:
                result.customers_blocked_open_prize += 1
            else:
                result.customer_ids.append(customer.id)

    if donor_months:
        last_year = dict(
            session.query(Item.donator_id, func.max(Item.year))
            .filter(Item.donator_id.isnot(None))
            .group_by(Item.donator_id)
            .all()
        )
        donators = session.query(Donator).filter(
            Donator.name != ANONYMIZED_PLACEHOLDER
        )
        if only is not None:
            donators = donators.filter(Donator.id.in_(only.donator_ids))
        for donator in donators:
            activity = _last_activity(last_year.get(donator.id), donator.updated_at)
            if activity is not None and is_expired(activity, donor_months, today):
                result.donator_ids.append(donator.id)

    return result
