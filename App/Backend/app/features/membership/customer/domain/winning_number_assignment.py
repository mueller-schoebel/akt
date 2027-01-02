"""Give ticket numbers to customers, taking over blank tickets (#234).

Setting up a year creates its tickets 1..N as blank ``WinningNumber`` rows,
each with the ``claim_secret`` of its printed QR code. Assigning a number by
hand therefore takes over the existing row and keeps its secret.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.shared.db.lock_timeout import lock_rows
from app.core.shared.exceptions import (
    AlreadyExistsError,
    NotFoundError,
    ValidationError,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer.domain.winning_number_limit import (
    raise_if_above_highest,
)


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
        ValidationError: Raised in the block, e.g. by ``assign_number``.
    """
    try:
        yield
        session.commit()
    except (AlreadyExistsError, ValidationError):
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
        ValidationError: ``winning_number.above_highest`` if the number is
            above the year's highest number.
        LockTimeoutError: ``winning_number.busy`` if another transaction
            (a portal claim) holds the ticket longer than ``DB_LOCK_TIMEOUT_MS``.
    """
    raise_if_above_highest(session, number, year)
    rows = lock_rows(
        session,
        select(WinningNumber)
        .where(WinningNumber.number == number, WinningNumber.year == year)
        .with_for_update()
        .execution_options(populate_existing=True),
        error_code="winning_number.busy",
        message="The ticket is in use by another request.",
    )
    ticket: WinningNumber | None = rows[0] if rows else None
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
