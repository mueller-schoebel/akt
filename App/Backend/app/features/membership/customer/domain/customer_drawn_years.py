"""Drawn years of a customer: what a deletion must keep (#985, #987, #1043).

Shared by the admin delete (``customer_deletion``) and the customer's
self-deletion in the portal (``CustomerAccountDeletionService``).
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.shared.db.lock_timeout import lock_rows
from app.features.membership.customer.domain.models import WinningNumber
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


def drawn_years(session: Session, customer_id: int) -> list[int]:
    """Years in which the customer holds a winning number and a draw exists.

    Shared by the admin delete and the customer's self-deletion in the
    portal (#987): a non-empty result means the customer must be
    anonymized, not deleted.

    Args:
        session: Session of the organization.
        customer_id: The customer.

    Returns:
        The drawn years (unordered, no duplicates).
    """
    rows = session.execute(
        select(WinningNumber.year)
        .where(
            WinningNumber.customer_id == customer_id,
            WinningNumber.year.in_(select(DrawResult.year)),
        )
        .distinct()
    )
    return [row[0] for row in rows]


def lock_drawn_years(session: Session, customer_id: int) -> list[int]:
    """Lock the customer's years against a draw, then return its drawn years (#1043).

    The "delete or anonymize" decision rests on ``drawn_years``. Without a
    lock, a draw committing between that check and the delete made the
    delete cascade away the numbers of the year just drawn. The draw locks
    its year's ``year_metadata`` row ``FOR UPDATE`` before it writes
    (``DrawService._execute_draw``); this takes ``FOR KEY SHARE`` on the
    rows of every year the customer holds a number in, so:

    - a draw already running makes this wait; ``drawn_years`` then runs
      after the draw's commit and sees it (READ COMMITTED: new statement,
      new snapshot);
    - a draw starting later waits until the caller commits the delete or
      the anonymization.

    ``FOR KEY SHARE`` blocks only the draw. Both deletion paths call this
    and must not commit before applying the decision. The winning-number,
    item and block year-lock guards take the same lock per year
    (``year_lock.year_has_draw_locked``, #1048). A year without
    ``year_metadata`` has no row to lock (metadata created *and* drawn
    inside the window slips through).

    Args:
        session: Session of the organization; the locks last until its commit.
        customer_id: The customer.

    Returns:
        The drawn years, as ``drawn_years``.
    """
    customer_years = select(WinningNumber.year).where(
        WinningNumber.customer_id == customer_id
    )
    lock_rows(
        session,
        select(YearMetadata.id).where(YearMetadata.year.in_(customer_years))
        .order_by(YearMetadata.year).with_for_update(read=True, key_share=True),
        error_code="draw.in_progress", message=f"A draw holds a year of customer {customer_id}.",
    )
    return drawn_years(session, customer_id)


def anonymize_keeping_drawn_years(
    session: Session, customer_id: int, drawn: list[int]
) -> None:
    """Org-schema part of the anonymization, shared with self-deletion (#987).

    Deletes the winning numbers of years without a draw and anonymizes the
    customer with the retention anonymizer: placeholder name, personal
    columns cleared, claim secrets replaced, prize-assignment address data
    cleared. ``portal_account_id`` is left in place; each caller handles the
    portal link its own way. The caller commits.

    Args:
        session: Session of the organization.
        customer_id: The customer.
        drawn: Its drawn years (from ``drawn_years``); numbers of these stay.
    """
    # Imported here: the organization domain imports the customer models.
    from app.features.membership.organization.domain.retention_anonymizer import (
        anonymize_customers,
    )

    session.query(WinningNumber).filter(
        WinningNumber.customer_id == customer_id,
        WinningNumber.year.notin_(drawn),
    ).delete(synchronize_session=False)
    anonymize_customers(session, [customer_id])
