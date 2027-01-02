"""Assembles the per-person GDPR export for one customer or donor (AT-207, Art. 15/20 DSGVO)."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app import db
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.membership.customer.domain.models import Customer
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.export.domain.person_export_schema import (
    CUSTOMER,
    CUSTOMER_ACCOUNT,
    DONATOR,
    EXPORT_SCHEMA_VERSION,
    ITEM,
)
from app.features.tombola.export.domain.person_export_serializers import (
    serialize_customer_prizes,
    serialize_push_subscriptions,
    serialize_row,
    serialize_single_day_draws,
)
from app.features.tombola.item.domain.item_model import Item


def _envelope(subject_type: str, person_id: int) -> dict[str, Any]:
    return {
        "schema_version": EXPORT_SCHEMA_VERSION,
        "subject_type": subject_type,
        "subject_id": person_id,
        "generated_at": datetime.now(UTC).isoformat(),
        "legal_basis": "Art. 15, Art. 20 DSGVO",
    }


def _portal_account(account_id: UUID | None) -> dict[str, Any] | None:
    """Non-secret facts about the linked PWA login (no hash, no push endpoints/keys)."""
    account = db.session.get(CustomerAccount, account_id) if account_id else None
    if account is None:
        return None
    data = serialize_row(CUSTOMER_ACCOUNT, account)
    data["push_subscriptions"] = serialize_push_subscriptions(account.id)
    return data


class PersonExportService:
    """Builds machine-readable exports of the data about one person in the current org."""

    @staticmethod
    def export_customer(customer_id: int) -> dict[str, Any]:
        """Export the data about one customer of the current organization, across all years.

        Internal notes and prizes of superseded draws are not included.

        Args:
            customer_id: Customer id within the current organization's schema.

        Returns:
            JSON-compatible dict with envelope, customer, winning numbers,
            draw assignments (resolved through the customer's winning
            numbers and year) and the non-secret portal-account facts.

        Raises:
            NotFoundError: If the customer does not exist in this organization.
        """
        session = get_current_org_session()
        customer = session.get(Customer, customer_id)
        if customer is None:
            raise NotFoundError(
                "Customer not found",
                error_code="customer.not_found",
            )
        return {
            "export": _envelope("customer", customer.id),
            "customer": serialize_row(CUSTOMER, customer),
            **serialize_customer_prizes(session, customer.id),
            "portal_account": _portal_account(customer.portal_account_id),
        }

    @staticmethod
    def export_donor(donator_id: int) -> dict[str, Any]:
        """Export all data about one donor of the current organization, across all years.

        Args:
            donator_id: Donator id within the current organization's schema.

        Returns:
            JSON-compatible dict with envelope, donor master data, donated items and the
            draws that put all of them on one day.

        Raises:
            NotFoundError: If the donor does not exist in this organization.
        """
        session = get_current_org_session()
        donator = session.get(Donator, donator_id)
        if donator is None:
            raise NotFoundError(
                "Donator not found",
                error_code="donator.not_found",
            )
        items = (
            session.query(Item)
            .filter_by(donator_id=donator.id)
            .order_by(Item.year, Item.id)
            .all()
        )
        donor = serialize_row(DONATOR, donator)
        donor["has_logo"] = donator.logo_path is not None
        return {
            "export": _envelope("donor", donator.id),
            "donor": donor,
            "items": [serialize_row(ITEM, i) for i in items],
            "single_day_draws": serialize_single_day_draws(session, donator.id),
        }
