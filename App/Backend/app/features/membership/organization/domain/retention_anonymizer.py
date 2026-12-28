"""Anonymize customers and donors in place (AT-208, completed by #861).

The columns to scrub are derived from the PII rules of ``flask anonymize-db``
(``app/core/anonymize/rules_org.py``): every DIRECT, QUASI or FREETEXT column
of ``customer`` and ``donators``. Unlike the staging command this never
invents lookalike values — nullable columns become NULL, required name
columns get a fixed placeholder — so nothing can be mistaken for a real
person and no key is needed. Rows, ids and winning numbers stay, so draw
statistics and prize records remain consistent.

Beyond the scrubbed columns (#861):

* the claim secrets of the customer's winning numbers (CRED) are replaced by
  fresh random ones nobody holds, so an old claim URL no longer resolves;
* ``customer.portal_account_id`` is cleared separately, *after* the
  shared-schema portal cleanup (see ``retention_portal``), so a failure in
  between leaves a marker the next run can pick up;
* ``donators.logo_path`` is kept by the scrub and cleared only once the
  file is gone (see ``retention_logos``), so a failed removal is retried.
"""

import uuid
from collections.abc import Iterable
from typing import Any

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.anonymize.rules_org import ORG_RULES
from app.core.shared.utils.claim_secret_crypto import (
    encrypt_claim_secret,
    hash_claim_secret,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.retention_candidates import (
    ANONYMIZED_PLACEHOLDER,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult

_PII_CATEGORIES = {"DIRECT", "QUASI", "FREETEXT"}
# Cleared in a later step, after the file behind it is gone.
_DEFERRED = {"customer": (), "donators": ("logo_path",)}


def scrub_values(model: Any, table: str) -> dict[str, object]:
    """Build the replacement values for one table from the PII rules.

    Args:
        model: The SQLAlchemy model class of ``table``.
        table: ``"customer"`` or ``"donators"``.

    Returns:
        Column name to replacement value (``None`` or the placeholder);
        deferred columns (``donators.logo_path``) are left out.
    """
    values: dict[str, object] = {}
    for column, (category, _rule) in ORG_RULES[table].items():
        if category in _PII_CATEGORIES and column not in _DEFERRED[table]:
            nullable = model.__table__.columns[column].nullable
            values[column] = None if nullable else ANONYMIZED_PLACEHOLDER
    return values


def _regenerate_claim_secrets(session: Session, customer_ids: list[int]) -> None:
    """Give every winning number of these customers a fresh, unknown claim secret.

    Per row, because ``claim_secret_lookup_hash`` is unique. The new
    plaintext is discarded: nobody holds it, so the old claim URL is dead.
    """
    for number in session.query(WinningNumber).filter(
        WinningNumber.customer_id.in_(customer_ids)
    ):
        secret = str(uuid.uuid4())
        number.claim_secret_encrypted = encrypt_claim_secret(secret)
        number.claim_secret_lookup_hash = hash_claim_secret(secret)
    session.flush()


def anonymize_customers(session: Session, ids: Iterable[int]) -> int:
    """Anonymize customers, their prize assignments and their claim secrets.

    ``portal_account_id`` is left in place on purpose; clear it with
    ``unlink_portal_accounts`` once the shared-schema cleanup committed.

    Args:
        session: Session of the organization (caller commits).
        ids: Customer ids.

    Returns:
        Number of customers changed.
    """
    ids = list(ids)
    if not ids:
        return 0
    numbers = (
        session.query(WinningNumber.number, WinningNumber.year)
        .filter(WinningNumber.customer_id.in_(ids))
        .all()
    )
    for number, year in numbers:
        results = session.query(DrawResult.id).filter(DrawResult.year == year)
        session.execute(
            update(DrawAssignment)
            .where(
                DrawAssignment.winning_number == number,
                DrawAssignment.draw_result_id.in_(results),
            )
            .values(address_snapshot=None, pending_change_request=None, notes=None)
        )
    _regenerate_claim_secrets(session, ids)
    session.execute(
        update(Customer)
        .where(Customer.id.in_(ids))
        .values(**scrub_values(Customer, "customer"))
    )
    return len(ids)


def portal_links(session: Session, ids: Iterable[int]) -> dict[int, uuid.UUID]:
    """Map customer id to portal account id for the given customers.

    Args:
        session: Session of the organization.
        ids: Customer ids.

    Returns:
        Only customers that still carry a portal link.
    """
    ids = list(ids)
    if not ids:
        return {}
    rows = session.query(Customer.id, Customer.portal_account_id).filter(
        Customer.id.in_(ids), Customer.portal_account_id.isnot(None)
    )
    return dict(rows.all())


def anonymized_with_portal_link(session: Session) -> list[int]:
    """Already anonymized customers whose portal link was never cleared.

    Left behind when a previous run failed between the org-schema commit and
    the shared-schema portal cleanup; the next run finishes them.

    Args:
        session: Session of the organization.

    Returns:
        Their customer ids.
    """
    rows = session.query(Customer.id).filter(
        Customer.first_name == ANONYMIZED_PLACEHOLDER,
        Customer.portal_account_id.isnot(None),
    )
    return [row[0] for row in rows]


def unlink_portal_accounts(session: Session, ids: Iterable[int]) -> None:
    """Clear ``portal_account_id`` on the given customers (caller commits).

    Args:
        session: Session of the organization.
        ids: Customer ids.
    """
    ids = list(ids)
    if ids:
        session.execute(
            update(Customer).where(Customer.id.in_(ids)).values(portal_account_id=None)
        )


def anonymize_donators(session: Session, ids: Iterable[int]) -> int:
    """Anonymize donors (``logo_path`` stays until the caller removed the file).

    Args:
        session: Session of the organization (caller commits).
        ids: Donator ids.

    Returns:
        Number of donors changed.
    """
    ids = list(ids)
    if not ids:
        return 0
    session.execute(
        update(Donator)
        .where(Donator.id.in_(ids))
        .values(**scrub_values(Donator, "donators"))
    )
    return len(ids)
