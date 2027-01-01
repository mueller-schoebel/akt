"""Lock the candidates of a retention run and check them again before anything is written.

Between the first search and the write, somebody may edit a person, assign a
winning number or a prize, or reopen a prize. The rows are therefore locked
and the search is repeated for them in the transaction that anonymizes.
"""

from datetime import date
from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.shared.db.lock_timeout import lock_rows
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.retention_candidates import (
    RetentionCandidates,
    find_candidates,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


def lock_candidates(
    session: Session,
    found: RetentionCandidates,
    customer_months: int,
    donor_months: int,
    today: date | None = None,
) -> RetentionCandidates:
    """Lock the candidates and return those that are still due.

    The customer and donor rows are locked ``FOR UPDATE``, which also blocks a
    new winning number or prize that refers to them (foreign key check). The
    customers' years are locked against a new draw, as in ``lock_drawn_years``,
    and their prize assignments against a status change. Every wait is bounded
    (``lock_rows``). The locks last until the caller commits.

    Args:
        session: Session of the organization.
        found: The candidates of the first search.
        customer_months: Customer retention (0 = never).
        donor_months: Donor retention (0 = never).
        today: Reference date; defaults to today (UTC).

    Returns:
        The candidates to anonymize, a subset of ``found``. Customers that now
        have an open prize are added to ``customers_blocked_open_prize``.

    Raises:
        LockTimeoutError: If another transaction holds a row too long.
    """
    numbers = WinningNumber.customer_id.in_(found.customer_ids)
    _lock(
        session,
        select(YearMetadata.id)
        .where(YearMetadata.year.in_(select(WinningNumber.year).where(numbers)))
        .order_by(YearMetadata.year)
        .with_for_update(read=True, key_share=True),
    )
    # Numbers before customers: the order in which reassigning a number locks them.
    _lock(session, select(WinningNumber.id).where(numbers).order_by(WinningNumber.id).with_for_update())
    for model, ids in ((Customer, found.customer_ids), (Donator, found.donator_ids)):
        _lock(session, select(model.id).where(model.id.in_(ids)).order_by(model.id).with_for_update())
    _lock(
        session,
        select(DrawAssignment.id)
        .join(DrawResult, DrawResult.id == DrawAssignment.draw_result_id)
        .join(
            WinningNumber,
            (WinningNumber.year == DrawResult.year) & (WinningNumber.number == DrawAssignment.winning_number),
        )
        .where(numbers)
        .order_by(DrawAssignment.id)
        .with_for_update(of=DrawAssignment),
    )
    session.expire_all()  # the first search left its (now old) rows in the session
    due = find_candidates(session, customer_months, donor_months, today, only=found)
    due.customers_blocked_open_prize += found.customers_blocked_open_prize
    return due


def _lock(session: Session, statement: Select[Any]) -> None:
    lock_rows(
        session,
        statement,
        error_code="retention.rows_busy",
        message="Another transaction holds a row of this retention run.",
    )
