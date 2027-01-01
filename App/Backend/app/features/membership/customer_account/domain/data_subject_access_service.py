"""Bundles every piece of personal data held for one CustomerAccount (DSGVO-15-20-01/02, Art. 15/20)."""

import uuid
from typing import Any

from sqlalchemy import or_

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import NotFoundError, RetryLaterError
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.portal_account_release import (
    organizations_with_customer,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.tombola.export.domain.person_export_schema import (
    CUSTOMER,
    CUSTOMER_ACCOUNT,
)
from app.features.tombola.export.domain.person_export_serializers import (
    serialize_customer_prizes,
    serialize_push_subscriptions,
    serialize_row,
)


class DataSubjectAccessService:
    """Assembles a self-contained JSON export of one CustomerAccount's data.

    Covers every org that has a customer of this account or a
    `CustomerAccountOrgLink` to it (contact details, winning numbers and
    draw assignments), and every captured push subscription. Which
    columns are exported is decided in `person_export_schema.py`, shared
    with the per-person export of the organizer app.
    """

    @staticmethod
    def export_account_data(customer_account_id: uuid.UUID) -> dict[str, Any]:
        """Bundle the calling/target account's data across every org and push subscription.

        Args:
            customer_account_id: The account's id.

        Returns:
            A dict with `account`, `organizations` (one entry per covered
            org, each with that org's `customer` record including its
            `winning_numbers` and `draw_assignments`), and
            `push_subscriptions`.

        Raises:
            NotFoundError: If no CustomerAccount with this id exists
                (`error_code="customer_account.not_found"`).
            RetryLaterError: If an org's schema could not be read; the
                export would be incomplete
                (`error_code="customer_account.export_incomplete"`).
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
            RetryLaterError: If an org's schema could not be read; the
                export would be incomplete
                (`error_code="customer_account.export_incomplete"`).
        """
        account = db.session.get(CustomerAccount, customer_account_id)
        if account is None:
            raise NotFoundError("Account not found", error_code="customer_account.not_found")

        organizations_data = []
        organization_ids: list[uuid.UUID] = []
        for organization in _covered_organizations(customer_account_id):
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
                        "customer": {
                            **serialize_row(CUSTOMER, customer),
                            **serialize_customer_prizes(session, customer.id),
                        }
                        if customer
                        else None,
                    }
                )
                organization_ids.append(organization.id)
            finally:
                session.close()

        data = {
            "account": serialize_row(CUSTOMER_ACCOUNT, account),
            "organizations": organizations_data,
            "push_subscriptions": serialize_push_subscriptions(account.id),
        }
        return data, organization_ids


def _covered_organizations(customer_account_id: uuid.UUID) -> list[Organization]:
    """Organizations with a customer of the account or a link to it, by name."""
    used_in = organizations_with_customer(customer_account_id)
    if used_in is None:
        raise RetryLaterError(
            "Account not exported: an organization could not be checked",
            error_code="customer_account.export_incomplete",
        )
    linked = db.session.query(CustomerAccountOrgLink.organization_id).filter_by(
        customer_account_id=customer_account_id
    )
    organizations: list[Organization] = (
        Organization.query.filter(
            or_(Organization.id.in_(used_in), Organization.id.in_(linked))
        )
        .order_by(Organization.name, Organization.id)
        .all()
    )
    return organizations
