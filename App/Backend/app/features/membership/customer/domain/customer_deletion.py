"""Delete a customer, or anonymize it if a drawn year depends on it (#985).

Winning numbers of a year that already has a draw are part of that draw's
record (#965 locks them) and must not be cascade-deleted. So the customer is anonymized exactly like the retention run
does (``retention_anonymizer``, #861): personal columns are cleared, claim
secrets replaced, the prize assignments' address data cleared and the portal
account released. The row, its id and the drawn-year numbers stay.

Winning numbers of years without a draw are deleted, as a plain delete
would: kept on an anonymized customer, a later draw could still assign a
prize to it.

Customers without any drawn-year number are deleted as before.

The customer's own erasure request in the portal
(``CustomerAccountDeletionService.delete_org_data``) shares this logic (#987),
so both paths keep the same numbers and marker. Both release the portal login
of an anonymized customer (#84); of a deleted one, only the self-deletion does:
the admin delete leaves link and login behind (bug #156). ``lock_drawn_years`` serializes the decision with a
concurrent draw (#1043).
"""

import logging
import uuid
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import db
from app.core.shared.db.lock_timeout import lock_rows
from app.core.shared.exceptions import NotFoundError
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.year.domain.year_metadata_model import YearMetadata

audit_logger = logging.getLogger("retention.audit")

DeletionOutcome = Literal["deleted", "anonymized"]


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


def _anonymize(
    session: Session, organization_id: uuid.UUID, customer_id: int, drawn: list[int]
) -> None:
    """Anonymize in the three commits of ``execute_retention``.

    (1) org schema: drop undrawn-year numbers, scrub the customer;
    (2) shared schema: release the portal account; (3) org schema: clear
    ``portal_account_id``. If step 2 or 3 fails, the customer is already
    anonymized but keeps its portal link, which a repeated delete or the next
    ``flask apply-retention --execute`` run finishes.
    """
    # Imported here: the organization domain imports the customer models.
    from app.features.membership.organization.domain.retention_anonymizer import (
        portal_links,
        unlink_portal_accounts,
    )
    from app.features.membership.organization.domain.retention_portal import (
        ensure_released,
        release_portal_accounts,
    )

    anonymize_keeping_drawn_years(session, customer_id, drawn)
    session.commit()
    accounts = portal_links(session, [customer_id])
    try:
        released = release_portal_accounts(organization_id, accounts.values(), True, accounts.keys())
        ensure_released(released)
        db.session.commit()
    except Exception:
        db.session.rollback()
        audit_logger.exception(
            "customer delete: portal step failed after the anonymization committed",
            extra={"organization_id": str(organization_id), "customer_id": customer_id},
        )
        raise
    unlink_portal_accounts(session, accounts.keys())
    session.commit()
    audit_logger.info(
        "customer delete: anonymized instead of deleted (drawn-year winning numbers)",
        extra={
            "organization_id": str(organization_id),
            "customer_id": customer_id,
            "drawn_years": sorted(drawn),
            "portal_links_removed": released.links_removed,
            "deleted_account_ids": [str(a) for a in released.deleted_account_ids],
        },
    )


def delete_or_anonymize_customer(
    session: Session, organization_id: uuid.UUID, customer_id: int
) -> DeletionOutcome:
    """Delete a customer, or anonymize it if it holds drawn-year winning numbers.

    Args:
        session: Session of the organization.
        organization_id: The organization's UUID (for the portal release).
        customer_id: The customer to delete.

    Returns:
        ``"deleted"`` or ``"anonymized"``.

    Raises:
        NotFoundError: If the customer does not exist
            (``error_code="customer.not_found"``).
    """
    customer = session.get(Customer, customer_id)
    if customer is None:
        raise NotFoundError(
            f"Customer with ID {customer_id} not found", error_code="customer.not_found"
        )
    drawn = lock_drawn_years(session, customer_id)
    if drawn:
        _anonymize(session, organization_id, customer_id, drawn)
        return "anonymized"
    session.delete(customer)
    session.commit()
    return "deleted"
