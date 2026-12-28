"""Portal step of the customer's self-deletion in one organization (#84)."""

import logging
import uuid

from app import db
from app.features.membership.organization.domain.retention_portal import (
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
        Whether the account was deleted.
    """
    audit = {"organization_id": str(organization_id), "customer_id": customer_id}
    try:
        released = release_portal_accounts(organization_id, [customer_account_id])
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
    return bool(released.deleted_account_ids)
