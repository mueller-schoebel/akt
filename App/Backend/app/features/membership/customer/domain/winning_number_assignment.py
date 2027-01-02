"""Give a year's ticket numbers to customers and take them back (#234).

Setting up a year creates its tickets 1..N as blank ``WinningNumber`` rows,
each with the ``claim_secret`` of its printed QR code. Assigning a number by
hand therefore takes over the existing row, and removing it from the customer
makes the ticket blank again. Both keep the row's secret, so the printed code
stays valid.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.shared.exceptions import AlreadyExistsError, NotFoundError
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


@contextmanager
def assignment_transaction(session: Session) -> Iterator[None]:
    """Commit the assignments made in the block, or roll all of them back.

    Args:
        session: The org session.

    Raises:
        AlreadyExistsError: ``winning_number.already_assigned`` if a number
            belongs to a customer or was inserted concurrently.
        NotFoundError: ``customer.not_found`` if the customer was deleted
            meanwhile.
    """
    try:
        yield
        session.commit()
    except AlreadyExistsError:
        session.rollback()
        raise
    except IntegrityError as e:
        session.rollback()
        if "uix_winning_number_year" in str(e.orig):
            raise AlreadyExistsError(
                "Winning number is already assigned for this year",
                error_code="winning_number.already_assigned",
            ) from e
        if "customer_id" in str(e.orig):
            raise NotFoundError("Customer not found", error_code="customer.not_found") from e
        raise


def assign_number(
    session: Session, customer: Customer, number: int, year: int
) -> WinningNumber:
    """Assign ``number`` to ``customer``: take over the blank ticket or add a row.

    The ticket row is locked (``FOR UPDATE``) like in the portal claim, so a
    claim and a manual assignment of the same ticket cannot both win. The
    caller checks the draw lock first, and assigns and commits within
    ``assignment_transaction``.
    Several numbers must be assigned in (year, number) order, otherwise two
    concurrent callers can deadlock.

    Args:
        session: The org session.
        customer: The new owner, already added to ``session``.
        number: The ticket number.
        year: The tombola year.

    Returns:
        The assigned winning number (not committed).

    Raises:
        AlreadyExistsError: ``winning_number.already_assigned`` if the number
            belongs to a customer, including ``customer`` itself.
    """
    ticket = cast(
        WinningNumber | None,
        session.execute(
            select(WinningNumber)
            .where(WinningNumber.number == number, WinningNumber.year == year)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none(),
    )
    if ticket is None:
        ticket = WinningNumber(customer=customer, number=number, year=year)
        session.add(ticket)
    elif ticket.customer_id is not None:
        raise AlreadyExistsError(
            "Winning number is already assigned for this year",
            error_code="winning_number.already_assigned",
        )
    else:
        ticket.customer = customer
    session.flush()
    return ticket


def _is_generated_ticket(session: Session, ticket: WinningNumber) -> bool:
    """Whether ``ticket`` belongs to the year's generated tickets 1..N.

    Rows do not record how they were created, so this is derived: the year has
    generated tickets if other blank ones exist or if 1..N is complete (all
    sold). A year without them only has numbers typed in by hand.
    """
    highest = (
        session.execute(
            select(YearMetadata.highest_ticket_number).where(YearMetadata.year == ticket.year)
        ).scalar_one_or_none()
        or 0
    )
    highest_blank: int | None = session.execute(
        select(func.max(WinningNumber.number)).where(
            WinningNumber.year == ticket.year,
            WinningNumber.customer_id.is_(None),
            WinningNumber.id != ticket.id,
        )
    ).scalar_one()
    if highest_blank is not None:
        return bool(ticket.number <= max(highest, highest_blank))
    if ticket.number > highest:
        return False
    existing = session.execute(
        select(func.count(WinningNumber.id)).where(
            WinningNumber.year == ticket.year, WinningNumber.number.between(1, highest)
        )
    ).scalar_one()
    return bool(existing == highest)


def release_number(session: Session, ticket: WinningNumber) -> None:
    """Take ``ticket`` away from its customer; the caller commits.

    A generated ticket becomes blank again and keeps its secret, so its
    printed QR code can still be claimed. Any other number (typed in by hand,
    never printed) is deleted.

    Args:
        session: The org session.
        ticket: The winning number, with its row locked by the caller.
    """
    if _is_generated_ticket(session, ticket):
        ticket.customer_id = None
        ticket.late_claimed_at = None
    else:
        session.delete(ticket)
