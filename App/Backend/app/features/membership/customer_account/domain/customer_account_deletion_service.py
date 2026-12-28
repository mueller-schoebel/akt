"""Business logic for customer-initiated account/org-data deletion (HAP-50)."""

import logging
import uuid
from typing import Any

from app import db
from app.core.shared.db.org_context import resolve_public_org
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.membership.customer.domain.customer_deletion import (
    anonymize_keeping_drawn_years,
    lock_drawn_years,
)
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.portal_account_release import (
    release_after_self_deletion,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.membership.organization.domain.retention_anonymizer import (
    unlink_portal_accounts,
)

audit_logger = logging.getLogger("retention.audit")


class CustomerAccountDeletionService:
    """Deletes or anonymizes a CustomerAccount's data, at the account's own request."""

    @staticmethod
    def delete_account(customer_account_id: uuid.UUID) -> None:
        """Hard-delete a CustomerAccount, unlinking it from every org it has claimed a prize in.

        Per-org `Customer`/`WinningNumber` rows are NOT touched — only the
        `Customer.portal_account_id` link is cleared, since each org's own
        bookkeeping (winning numbers, draw assignments, tax-relevant
        records) belongs to that org, not to this account. `CustomerAccountOrgLink`
        and `PushSubscription` rows cascade-delete at the DB level
        (`ondelete="CASCADE"` FKs to `customer_account.id`), so only the
        cross-schema `Customer.portal_account_id` link needs explicit
        clearing here.

        Args:
            customer_account_id: The calling account's id.

        Raises:
            NotFoundError: If no CustomerAccount with this id exists
                (`error_code="customer_account.not_found"`).
        """
        account = db.session.get(CustomerAccount, customer_account_id)
        if account is None:
            raise NotFoundError("Account not found", error_code="customer_account.not_found")

        links = CustomerAccountOrgLink.query.filter_by(
            customer_account_id=customer_account_id
        ).all()
        organizations = {
            org.id: org
            for org in Organization.query.filter(
                Organization.id.in_([link.organization_id for link in links])
            ).all()
        }

        for link in links:
            organization = organizations.get(link.organization_id)
            if organization is None:
                # Org was hard/soft-deleted since the link was created —
                # nothing to unlink.
                continue
            session = get_org_session(organization.id)
            try:
                customer = (
                    session.query(Customer)
                    .filter_by(portal_account_id=customer_account_id)
                    .first()
                )
                if customer is not None:
                    customer.portal_account_id = None
                    session.commit()
            finally:
                session.close()

        db.session.delete(account)
        db.session.commit()

    @staticmethod
    def delete_org_data(customer_account_id: uuid.UUID, org_slug: str) -> dict[str, Any]:
        """Erase (or anonymize) the calling account's data in one org.

        Same rule and same domain logic as the admin delete (#987, #985,
        ``customer_deletion``): a `Customer` holding a winning number in a
        year that already has a draw is anonymized, not deleted, since those
        numbers are the draw's record (year lock #965; GDPR Art. 17(3)(b)).
        The retention anonymizer scrubs it: placeholder name
        ``[anonymisiert]``, personal columns cleared, claim secrets replaced,
        prize-assignment address data cleared. Its drawn-year numbers stay,
        numbers of years without a draw are deleted. A `Customer` without
        drawn-year numbers is deleted outright, cascading to its numbers.

        Then this org's `CustomerAccountOrgLink` is removed and, if no other
        organization uses the account, the account itself with its push
        subscriptions (#84), by the same rule as the admin anonymization and
        the retention run (``release_portal_accounts``). This also runs if no
        `Customer` but a link is left, so a retry cleans up after a call that
        failed between the org-schema commit and the portal step. An account
        with neither `Customer` nor link here is never touched.

        Args:
            customer_account_id: The calling account's id.
            org_slug: The organization's public slug.

        Returns:
            `{"deleted": bool, "anonymized": bool, "account_deleted": bool}` —
            exactly one of the first two is `True` if the account had a
            `Customer` row in this org, both `False` if it didn't.
            `account_deleted` tells whether the login is gone as well.

        Raises:
            NotFoundError: If `org_slug` doesn't resolve to an active
                organization (`error_code="organization.not_found"`).
            PermissionError: If the org's PWA is disabled
                (`error_code="organization.pwa_disabled"`), raised by
                `resolve_public_org`.
        """
        organization = resolve_public_org(org_slug)
        session = get_org_session(organization.id)
        try:
            customer = (
                session.query(Customer)
                .filter_by(portal_account_id=customer_account_id)
                .first()
            )
            if customer is None:
                # Nothing left in this org, but a link may be left over from
                # an earlier call that failed after its org-schema commit.
                # Without a link nothing was erased here: keep the account.
                has_link = (
                    CustomerAccountOrgLink.query.filter_by(
                        customer_account_id=customer_account_id,
                        organization_id=organization.id,
                    ).first()
                    is not None
                )
                account_deleted = has_link and release_after_self_deletion(
                    customer_account_id, organization.id
                )
                return {
                    "deleted": False,
                    "anonymized": False,
                    "account_deleted": account_deleted,
                }
            customer_id = customer.id
            # Locks the customer's years against a concurrent draw until
            # the commit below, so the decision cannot go stale (#1043).
            drawn = lock_drawn_years(session, customer_id)

            # Anonymize/delete the org-schema data *before* removing the
            # cross-schema CustomerAccountOrgLink (committed separately,
            # below, since it lives on a different DB connection): if the
            # process dies between the two commits, the worst case is a
            # link that still points at already-erased/anonymized data
            # rather than a dangling link pointing at PII that was never
            # touched. A retry removes that leftover link (branch above).
            if drawn:
                anonymize_keeping_drawn_years(session, customer_id, drawn)
                unlink_portal_accounts(session, [customer_id])
                session.commit()
                audit_logger.info(
                    "customer self-deletion: anonymized instead of deleted "
                    "(drawn-year winning numbers)",
                    extra={
                        "organization_id": str(organization.id),
                        "customer_id": customer_id,
                        "drawn_years": sorted(drawn),
                    },
                )
            else:
                # No drawn year, hence no DrawAssignment to scrub: every
                # assignment belongs to a DrawResult (draw_result_id is NOT
                # NULL), and one matching a number of this customer would
                # make that number's year a drawn year.
                session.delete(customer)
                session.commit()

            account_deleted = release_after_self_deletion(
                customer_account_id, organization.id, customer_id
            )
            return {
                "deleted": not drawn,
                "anonymized": bool(drawn),
                "account_deleted": account_deleted,
            }
        finally:
            session.close()
