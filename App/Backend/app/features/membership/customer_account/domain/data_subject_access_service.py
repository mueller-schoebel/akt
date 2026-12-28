"""Bundles every piece of personal data held for one CustomerAccount (DSGVO-15-20-01/02, Art. 15/20)."""

import uuid
from typing import Any

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


class DataSubjectAccessService:
    """Assembles a self-contained JSON export of one CustomerAccount's data.

    Covers every org this account has ever claimed a prize in (contact
    details + winning numbers, via `CustomerAccountOrgLink`) and every
    captured push subscription — the same three data sources
    `CustomerAccountDeletionService` touches when deleting this account,
    just read instead of erased.
    """

    @staticmethod
    def export_account_data(customer_account_id: uuid.UUID) -> dict[str, Any]:
        """Bundle the calling/target account's data across every org and push subscription.

        Args:
            customer_account_id: The account's id.

        Returns:
            A dict with `account`, `organizations` (one entry per linked
            org, each with that org's `customer` contact/winning-number
            data), and `push_subscriptions`.

        Raises:
            NotFoundError: If no CustomerAccount with this id exists
                (`error_code="customer_account.not_found"`).
        """
        return DataSubjectAccessService.export_account_data_with_org_ids(
            customer_account_id
        )[0]

    @staticmethod
    def export_account_data_with_org_ids(
        customer_account_id: uuid.UUID,
    ) -> tuple[dict[str, Any], list[uuid.UUID]]:
        """Same export as `export_account_data`, plus the ids of the orgs it covers.

        The ids feed the `export.created` event (#1084) without a second
        query; the payload itself carries only org names and slugs.

        Args:
            customer_account_id: The account's id.

        Returns:
            The export dict and the ids of the organizations in its
            `organizations` list, in the same order.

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
        } if links else {}

        organizations_data = []
        organization_ids: list[uuid.UUID] = []
        for link in links:
            organization = organizations.get(link.organization_id)
            if organization is None:
                continue
            session = get_org_session(organization.id)
            try:
                customer = (
                    session.query(Customer)
                    .filter_by(portal_account_id=customer_account_id)
                    .first()
                )
                organizations_data.append(
                    {
                        "organization_name": organization.name,
                        "organization_slug": organization.slug,
                        "customer": customer.to_dict(include_winning_numbers=True)
                        if customer
                        else None,
                    }
                )
                organization_ids.append(organization.id)
            finally:
                session.close()

        push_subscriptions = PushSubscription.query.filter_by(
            customer_account_id=customer_account_id
        ).all()

        data = {
            "account": account.to_dict(),
            "organizations": organizations_data,
            "push_subscriptions": [
                {
                    "endpoint": subscription.endpoint,
                    "created_at": subscription.created_at.isoformat(),
                    "consent_timestamp": subscription.consent_timestamp.isoformat(),
                }
                for subscription in push_subscriptions
            ],
        }
        return data, organization_ids
