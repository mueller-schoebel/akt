"""Release the customer-portal accounts of anonymized customers (#861).

A ``CustomerAccount`` is one login across several organizations, so the
retention run of one organization must not delete an account another
organization still uses. Rule (maintainer decision on #861): remove this
organization's ``CustomerAccountOrgLink``; delete the account and its push
subscriptions only if nothing else refers to it. "Nothing else" means no
other org link **and** no ``customer.portal_account_id`` in any other
organization's schema: contact self-service creates such customers without
a link row. If another schema cannot be checked, the account is kept.
Token-blacklist rows go with the account (``ondelete="CASCADE"``).

Works on the shared/default bind (``db.session``); the caller commits.
"""

import logging
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.organization.domain.organization_model import Organization

audit_logger = logging.getLogger("retention.audit")


@dataclass
class PortalRelease:
    """What the portal cleanup changed (or would change, in a dry run).

    Attributes:
        links_removed: Number of ``customer_account_org_link`` rows of this
            organization.
        deleted_account_ids: Accounts deleted (nothing else refers to them).
    """

    links_removed: int = 0
    deleted_account_ids: list[uuid.UUID] = field(default_factory=list)


def _referenced_in_other_schemas(
    organization_id: uuid.UUID, account_ids: list[uuid.UUID]
) -> set[uuid.UUID]:
    """Accounts that a customer of another organization still points to.

    An organization whose schema cannot be queried counts as referencing
    every account (it cannot be proven that it does not).
    """
    found: set[uuid.UUID] = set()
    others = Organization.query.filter(Organization.id != organization_id).all()
    for other in others:
        session = get_org_session(other.id)
        try:
            rows = session.query(Customer.portal_account_id).filter(
                Customer.portal_account_id.in_(account_ids)
            )
            found.update(row[0] for row in rows)
        except SQLAlchemyError:
            audit_logger.exception(
                "retention: org schema not checkable, portal accounts kept",
                extra={"organization_id": str(other.id)},
            )
            return set(account_ids)
        finally:
            session.close()
    return found


def release_portal_accounts(
    organization_id: uuid.UUID,
    account_ids: Iterable[uuid.UUID],
    execute: bool = True,
) -> PortalRelease:
    """Unlink accounts from one organization and delete the ones left unused.

    In execute mode the account rows are locked (``SELECT ... FOR UPDATE``)
    before anything is checked: a concurrent claim inserting a new org link
    must take a key-share lock on the account (foreign key), so it either
    committed before (and is seen here) or waits and then fails on the
    deleted account. Idempotent: unknown accounts and missing links are
    skipped.

    Args:
        organization_id: The organization whose customers were anonymized.
        account_ids: Portal account ids those customers were linked to.
        execute: False only counts what would be removed.

    Returns:
        The number of links removed and the ids of deleted accounts.
    """
    ids = sorted(set(account_ids), key=str)
    result = PortalRelease()
    if not ids:
        return result
    accounts = db.session.query(CustomerAccount.id).filter(CustomerAccount.id.in_(ids))
    if execute:
        accounts = accounts.with_for_update()
    existing = [row[0] for row in accounts.order_by(CustomerAccount.id)]
    own_links = CustomerAccountOrgLink.query.filter(
        CustomerAccountOrgLink.customer_account_id.in_(ids),
        CustomerAccountOrgLink.organization_id == organization_id,
    )
    result.links_removed = (
        own_links.delete(synchronize_session=False) if execute else own_links.count()
    )
    linked_elsewhere = {
        row[0]
        for row in db.session.query(CustomerAccountOrgLink.customer_account_id).filter(
            CustomerAccountOrgLink.customer_account_id.in_(existing),
            CustomerAccountOrgLink.organization_id != organization_id,
        )
    }
    unlinked = [a for a in existing if a not in linked_elsewhere]
    referenced = (
        _referenced_in_other_schemas(organization_id, unlinked) if unlinked else set()
    )
    for account_id in sorted(referenced, key=str):
        audit_logger.info(
            "retention: portal account kept, used by another organization",
            extra={
                "organization_id": str(organization_id),
                "account_id": str(account_id),
            },
        )
    result.deleted_account_ids = [a for a in unlinked if a not in referenced]
    if execute and result.deleted_account_ids:
        PushSubscription.query.filter(
            PushSubscription.customer_account_id.in_(result.deleted_account_ids)
        ).delete(synchronize_session=False)
        CustomerAccount.query.filter(
            CustomerAccount.id.in_(result.deleted_account_ids)
        ).delete(synchronize_session=False)
        db.session.flush()
    return result
