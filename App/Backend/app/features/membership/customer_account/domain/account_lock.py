"""Serialize using a login in an organization with deleting it (#84).

A customer in an organization's schema refers to its login only by value:
no foreign key stops the login from being deleted meanwhile. So whoever
creates such a customer holds ``FOR KEY SHARE`` on the login's row until
the org schema is committed (``account_in_use``), and whoever deletes the
login holds ``FOR UPDATE`` while it looks for customers.

Lock order: the login first, then rows of an org schema. The two live on
different connections, so Postgres would not detect a deadlock; the wait
is bounded by ``lock_rows`` as well.
"""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import db
from app.core.shared.db.lock_timeout import lock_rows
from app.core.shared.exceptions import NotFoundError
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)


def lock_account(customer_account_id: uuid.UUID, *, for_deletion: bool) -> bool:
    """Lock the login's row until ``db.session`` commits or rolls back.

    Args:
        customer_account_id: The login.
        for_deletion: ``FOR UPDATE`` (excludes everyone) instead of
            ``FOR KEY SHARE`` (excludes only a deletion).

    Returns:
        Whether the login exists.

    Raises:
        LockTimeoutError: If another request holds the row too long
            (``error_code="customer_account.busy"``).
    """
    statement = select(CustomerAccount.id).where(CustomerAccount.id == customer_account_id)
    rows = lock_rows(
        db.session(),
        statement.with_for_update(read=not for_deletion, key_share=not for_deletion),
        error_code="customer_account.busy",
        message="Another request is using this customer account.",
    )
    return bool(rows)


@contextmanager
def account_in_use(customer_account_id: uuid.UUID) -> Iterator[None]:
    """Keep the login from being deleted while the block runs.

    The block must commit its org session before it commits ``db.session``,
    which releases the lock.

    Args:
        customer_account_id: The login.

    Yields:
        Nothing.

    Raises:
        NotFoundError: If the login is gone
            (``error_code="customer_account.not_found"``).
        LockTimeoutError: See ``lock_account``.
    """
    try:
        if not lock_account(customer_account_id, for_deletion=False):
            raise NotFoundError(
                "Customer account not found", error_code="customer_account.not_found"
            )
        yield
    finally:
        db.session.rollback()


def portal_customer(session: Session, customer_account_id: uuid.UUID) -> Customer | None:
    """The login's customer in one organization (at most one: unique column).

    Args:
        session: Session of the organization.
        customer_account_id: The login.

    Returns:
        The customer, or None.
    """
    return session.query(Customer).filter_by(portal_account_id=customer_account_id).first()


def usable_portal_customer(session: Session, customer_account_id: uuid.UUID) -> Customer | None:
    """The login's customer in one org, for a caller that writes to it.

    An anonymized customer can still carry its portal id: between release and
    unlink, or after ``customer_account.release_pending``. New data must not
    end up on that row, and a later retention run would take the login for
    unused. So the row is unlinked here (flushed, the caller commits) and the
    caller creates a new customer. Call it within ``account_in_use``.

    Args:
        session: Session of the organization.
        customer_account_id: The login.

    Returns:
        The customer, or None if there is none or only an anonymized one.
    """
    # Imported here: the organization domain imports the customer models.
    from app.features.membership.organization.domain.retention_candidates import (
        ANONYMIZED_PLACEHOLDER,
    )

    customer = portal_customer(session, customer_account_id)
    if customer is None or customer.first_name != ANONYMIZED_PLACEHOLDER:
        return customer
    customer.portal_account_id = None
    session.flush()
    return None


def ensure_org_link(customer_account_id: uuid.UUID, organization_id: uuid.UUID) -> None:
    """Insert the login's link to an organization unless it exists (caller commits).

    Only the duplicate is ignored; a missing login or organization still
    raises ``IntegrityError`` (foreign key).

    Args:
        customer_account_id: The login.
        organization_id: The organization.
    """
    db.session.execute(
        insert(CustomerAccountOrgLink)
        .values(customer_account_id=customer_account_id, organization_id=organization_id)
        .on_conflict_do_nothing(constraint="uq_customer_account_org_link")
    )
