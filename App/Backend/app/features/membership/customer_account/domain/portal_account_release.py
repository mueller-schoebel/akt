"""Portal steps of the customer's self-deletion: one organization (#84), all of them (#159)."""

import logging
import uuid

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import RetryLaterError
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_portal import (
    accounts_in_schema,
    ensure_released,
    release_portal_accounts,
)

audit_logger = logging.getLogger("retention.audit")


def release_after_self_deletion(
    customer_account_id: uuid.UUID,
    organization_id: uuid.UUID,
    customer_id: int | None = None,
) -> bool:
    """Remove the org link; delete the account if no other org uses it (idempotent).

    Args:
        customer_account_id: The calling account's id.
        organization_id: The organization whose data was erased.
        customer_id: The erased customer, for the audit entry (``None`` in
            a retry that finds only the link).

    Returns:
        Whether the account no longer exists (also if it was gone before).

    Raises:
        RetryLaterError: If another organization's schema could not be
            checked; link and account stay for a repeated call.
    """
    audit = {"organization_id": str(organization_id), "customer_id": customer_id}
    try:
        released = release_portal_accounts(
            organization_id,
            [customer_account_id],
            released_customer_ids=[] if customer_id is None else [customer_id],
        )
        ensure_released(released)
        gone = not CustomerAccount.query.filter_by(id=customer_account_id).count()
        db.session.commit()
    except Exception:
        db.session.rollback()
        audit_logger.exception(
            "customer self-deletion: portal step failed after the erasure committed",
            extra=audit,
        )
        raise
    audit_logger.info(
        "customer self-deletion: portal account released",
        extra={
            **audit,
            "portal_links_removed": released.links_removed,
            "deleted_account_ids": [str(a) for a in released.deleted_account_ids],
        },
    )
    return gone


def organizations_with_customer(customer_account_id: uuid.UUID) -> list[uuid.UUID] | None:
    """Organizations whose schema has a customer of this account.

    Asks the schemas themselves, not ``CustomerAccountOrgLink``: contact
    self-service creates customers without a link row. Soft-deleted
    organizations count too, they can be restored.

    Args:
        customer_account_id: The account to look for.

    Returns:
        The organization ids, or ``None`` if a schema could not be read.
    """
    used_in = []
    for (organization_id,) in db.session.query(Organization.id).all():
        found = accounts_in_schema(organization_id, [customer_account_id], [])
        if found is None:
            return None
        if found:
            used_in.append(organization_id)
    return used_in


def unlink_in_all_organizations(customer_account_id: uuid.UUID) -> None:
    """Clear the account's ``portal_account_id`` in every organization's schema (#159).

    Covers every organization of ``organizations_with_customer``. All schemas
    are read before the first change. The caller holds the account lock
    (``lock_account``), so no customer is added meanwhile.

    Args:
        customer_account_id: The account about to be deleted.

    Raises:
        RetryLaterError: If a schema could not be read; nothing was changed
            (``error_code="customer_account.deletion_pending"``).
    """
    used_in = organizations_with_customer(customer_account_id)
    if used_in is None:
        raise RetryLaterError(
            "Account not deleted: an organization could not be checked",
            error_code="customer_account.deletion_pending",
        )
    for organization_id in used_in:
        session = get_org_session(organization_id)
        try:
            session.query(Customer).filter_by(portal_account_id=customer_account_id).update(
                {"portal_account_id": None}, synchronize_session=False
            )
            session.commit()
        finally:
            session.close()
