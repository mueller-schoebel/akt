"""Release the customer-portal accounts of anonymized customers (#861).

A ``CustomerAccount`` is one login across several organizations, so the
retention run of one organization must not delete an account another
organization still uses. Rule (maintainer decision on #861): remove this
organization's ``CustomerAccountOrgLink``; delete the account and its push
subscriptions only if nothing else refers to it. "Nothing else" means no
other org link **and** no ``customer.portal_account_id`` in any other
organization's schema: contact self-service creates such customers without
a link row. If another schema cannot be checked, account **and** link are
kept and the account is reported as unverifiable, so that a later run can
finish (#84). A customer created meanwhile in this organization keeps both too.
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
from app.core.shared.exceptions import RetryLaterError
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
        unverifiable_account_ids: Accounts left untouched, link included,
            because another schema could not be checked. The caller must keep
            ``portal_account_id`` and have the release repeated.
    """

    links_removed: int = 0
    deleted_account_ids: list[uuid.UUID] = field(default_factory=list)
    unverifiable_account_ids: list[uuid.UUID] = field(default_factory=list)


def ensure_released(release: PortalRelease) -> None:
    """Raise if an account could not be released; the caller rolls back and is repeated.

    Raises:
        RetryLaterError: ``error_code="customer_account.release_pending"``.
    """
    if release.unverifiable_account_ids:
        raise RetryLaterError(
            "Portal account not released: another organization could not be checked",
            error_code="customer_account.release_pending",
        )


def accounts_in_schema(
    organization_id: uuid.UUID, account_ids: list[uuid.UUID], ignore: list[int]
) -> set[uuid.UUID] | None:
    """Accounts that customers of one organization point to; None if not checkable."""
    session = get_org_session(organization_id)
    try:
        rows = session.query(Customer.portal_account_id).filter(
            Customer.portal_account_id.in_(account_ids), Customer.id.notin_(ignore)
        )
        return {row[0] for row in rows}
    except SQLAlchemyError:
        audit_logger.exception(
            "retention: org schema not checkable, portal accounts kept",
            extra={"organization_id": str(organization_id)},
        )
        return None
    finally:
        session.close()


def _referenced_in_other_schemas(
    organization_id: uuid.UUID, account_ids: list[uuid.UUID]
) -> tuple[set[uuid.UUID], bool]:
    """Accounts that customers of other organizations point to, and if all could be checked."""
    found: set[uuid.UUID] = set()
    complete = True
    others = db.session.query(Organization.id).filter(Organization.id != organization_id)
    for (other_id,) in others.all():
        accounts = accounts_in_schema(other_id, account_ids, [])
        if accounts is None:
            complete = False
        else:
            found |= accounts
    return found, complete


def release_portal_accounts(
    organization_id: uuid.UUID,
    account_ids: Iterable[uuid.UUID],
    execute: bool = True,
    released_customer_ids: Iterable[int] = (),
) -> PortalRelease:
    """Unlink accounts from one organization and delete the ones left unused.

    In execute mode the account rows are locked (``SELECT ... FOR UPDATE``)
    before anything is checked: a claim or contact self-service creating a
    customer holds a key-share lock on the account until its org schema is
    committed (``account_lock``), so it either committed before (and is seen
    here) or waits and then finds the account gone. Idempotent: unknown
    accounts and missing links are skipped.

    Args:
        organization_id: The organization whose customers were anonymized.
        account_ids: Portal account ids those customers were linked to.
        execute: False only counts what would be removed.
        released_customer_ids: Those customers, if they still carry their
            ``portal_account_id``. Any other customer of this organization
            pointing to an account keeps account and link.

    Returns:
        The number of links removed and the ids of deleted and of
        unverifiable accounts.
    """
    ids = sorted(set(account_ids), key=str)
    result = PortalRelease()
    if not ids:
        return result
    accounts = db.session.query(CustomerAccount.id).filter(CustomerAccount.id.in_(ids))
    if execute:
        accounts = accounts.with_for_update()
    existing = [row[0] for row in accounts.order_by(CustomerAccount.id)]
    used_here = accounts_in_schema(organization_id, existing, list(released_customer_ids))
    if used_here is None:
        result.unverifiable_account_ids = existing
        return result
    linked_elsewhere = {
        row[0]
        for row in db.session.query(CustomerAccountOrgLink.customer_account_id).filter(
            CustomerAccountOrgLink.customer_account_id.in_(existing),
            CustomerAccountOrgLink.organization_id != organization_id,
        )
    }
    unlinked = [a for a in existing if a not in linked_elsewhere | used_here]
    referenced, complete = (
        _referenced_in_other_schemas(organization_id, unlinked) if unlinked else (set(), True)
    )
    # A dry run reports counts only, no account ids.
    for account_id in sorted(referenced, key=str) if execute else ():
        audit_logger.info(
            "retention: portal account kept, used by another organization",
            extra={
                "organization_id": str(organization_id),
                "account_id": str(account_id),
            },
        )
    unused = [a for a in unlinked if a not in referenced]
    if complete:
        result.deleted_account_ids = unused
    else:
        result.unverifiable_account_ids = unused
    own_links = CustomerAccountOrgLink.query.filter(
        CustomerAccountOrgLink.customer_account_id.in_(ids),
        CustomerAccountOrgLink.customer_account_id.notin_(
            used_here.union(result.unverifiable_account_ids)
        ),
        CustomerAccountOrgLink.organization_id == organization_id,
    )
    result.links_removed = (
        own_links.delete(synchronize_session=False) if execute else own_links.count()
    )
    if execute and result.deleted_account_ids:
        PushSubscription.query.filter(
            PushSubscription.customer_account_id.in_(result.deleted_account_ids)
        ).delete(synchronize_session=False)
        CustomerAccount.query.filter(
            CustomerAccount.id.in_(result.deleted_account_ids)
        ).delete(synchronize_session=False)
        db.session.flush()
    return result
