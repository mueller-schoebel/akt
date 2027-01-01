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
so both paths keep the same numbers and marker. Both release the portal login,
of an anonymized (#84) as of a deleted customer (#156). ``lock_drawn_years``
serializes the decision with a concurrent draw (#1043).
"""

import logging
import uuid
from typing import Literal

from sqlalchemy.orm import Session

from app import db
from app.core.shared.exceptions import NotFoundError
from app.features.membership.customer.domain.customer_drawn_years import (
    anonymize_keeping_drawn_years,
    lock_drawn_years,
)
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.account_lock import lock_account

audit_logger = logging.getLogger("retention.audit")

DeletionOutcome = Literal["deleted", "anonymized"]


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


def _hard_delete(session: Session, organization_id: uuid.UUID, customer: Customer) -> None:
    """Delete the customer and release its portal account (#156).

    The admin repeats a failed delete by customer id, so the row must outlive
    every failure: the release is committed before the org schema. If only the
    second commit fails, the customer keeps the id of a released account and a
    repeated delete finishes. The delete is flushed first, so that an error in
    it leaves the account alone.
    """
    # Imported here: the organization domain imports the customer models.
    from app.features.membership.organization.domain.retention_portal import (
        ensure_released,
        release_portal_accounts,
    )

    customer_id, account_id = customer.id, customer.portal_account_id
    session.delete(customer)
    if account_id is None:
        session.commit()
        return
    session.flush()
    released = release_portal_accounts(
        organization_id, [account_id], released_customer_ids=[customer_id]
    )
    ensure_released(released)
    db.session.commit()
    session.commit()
    audit_logger.info(
        "customer delete: portal account released",
        extra={
            "organization_id": str(organization_id),
            "customer_id": customer_id,
            "portal_links_removed": released.links_removed,
            "deleted_account_ids": [str(a) for a in released.deleted_account_ids],
        },
    )


def _load(session: Session, customer_id: int) -> Customer:
    """The customer's current row, or ``NotFoundError``."""
    customer = session.get(Customer, customer_id, populate_existing=True)
    if customer is None:
        raise NotFoundError(
            f"Customer with ID {customer_id} not found", error_code="customer.not_found"
        )
    return customer


def delete_or_anonymize_customer(
    session: Session, organization_id: uuid.UUID, customer_id: int
) -> DeletionOutcome:
    """Delete a customer, or anonymize it if it holds drawn-year winning numbers.

    A portal account is locked before anything in the org schema (lock order
    of ``account_lock``), so no claim uses the customer meanwhile. Rolls back
    ``db.session`` at the end, which releases that lock on every path.

    Args:
        session: Session of the organization.
        organization_id: The organization's UUID (for the portal release).
        customer_id: The customer to delete.

    Returns:
        ``"deleted"`` or ``"anonymized"``.

    Raises:
        NotFoundError: If the customer does not exist
            (``error_code="customer.not_found"``).
        RetryLaterError: If the portal account could not be released yet
            (``error_code="customer_account.release_pending"``). The customer
            is still there (unchanged, or anonymized); repeat the call.
        LockTimeoutError: The portal account or a draw year is locked.
    """
    customer = _load(session, customer_id)
    try:
        if customer.portal_account_id is not None:
            lock_account(customer.portal_account_id, for_deletion=True)
            customer = _load(session, customer_id)  # may have changed while waiting
        drawn = lock_drawn_years(session, customer_id)
        if drawn:
            _anonymize(session, organization_id, customer_id, drawn)
            return "anonymized"
        _hard_delete(session, organization_id, customer)
    except Exception:
        session.rollback()
        raise
    else:
        return "deleted"
    finally:
        db.session.rollback()
