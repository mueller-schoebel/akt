"""Assembles the per-person GDPR export for one customer or donor (AT-207, Art. 15/20 DSGVO)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app import db
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_supersession import is_current_draw
from app.features.tombola.export.domain.person_export_schema import (
    CUSTOMER,
    CUSTOMER_ACCOUNT,
    DONATOR,
    DRAW_ASSIGNMENT,
    EXPORT_SCHEMA_VERSION,
    ITEM,
    PUSH_SUBSCRIPTION,
    WINNING_NUMBER,
    PersonExportTable,
)
from app.features.tombola.item.domain.item_model import Item


def _value(raw: Any) -> Any:
    """Convert a column value into its JSON representation."""
    if isinstance(raw, datetime | date):
        return raw.isoformat()
    if isinstance(raw, Decimal):
        return str(raw)
    if isinstance(raw, UUID):
        return str(raw)
    return raw


def serialize_row(spec: PersonExportTable, row: Any) -> dict[str, Any]:
    """Serialize one row, emitting exactly the columns the schema exports.

    Args:
        spec: Export decision for the row's table.
        row: The model instance.

    Returns:
        Mapping of exported column key to JSON-compatible value.
    """
    return {column: _value(getattr(row, column)) for column in spec.exported}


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
    subscriptions = (
        PushSubscription.query.filter_by(customer_account_id=account.id)
        .order_by(PushSubscription.created_at)
        .all()
    )
    data = serialize_row(CUSTOMER_ACCOUNT, account)
    data["push_subscriptions"] = [
        serialize_row(PUSH_SUBSCRIPTION, s) for s in subscriptions
    ]
    return data


class PersonExportService:
    """Builds machine-readable exports of everything stored about one person in the current org."""

    @staticmethod
    def export_customer(customer_id: int) -> dict[str, Any]:
        """Export all data about one customer of the current organization, across all years.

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
                f"Customer with ID {customer_id} not found",
                error_code="customer.not_found",
            )
        numbers = (
            session.query(WinningNumber)
            .filter_by(customer_id=customer.id)
            .order_by(WinningNumber.year, WinningNumber.number)
            .all()
        )
        assignments: list[dict[str, Any]] = []
        for wn in numbers:
            rows = (
                session.query(DrawAssignment)
                .filter(
                    DrawAssignment.winning_number == wn.number,
                    DrawAssignment.draw_date >= date(wn.year, 1, 1),
                    DrawAssignment.draw_date <= date(wn.year, 12, 31),
                )
                .order_by(DrawAssignment.draw_date, DrawAssignment.id)
                .all()
            )
            for row in rows:
                entry = serialize_row(DRAW_ASSIGNMENT, row)
                entry["item_name"] = row.item.name if row.item else None
                # Kept for completeness, but recognizable as no longer valid.
                entry["superseded"] = not is_current_draw(session, row.draw_result_id)
                assignments.append(entry)
        return {
            "export": _envelope("customer", customer.id),
            "customer": serialize_row(CUSTOMER, customer),
            "winning_numbers": [serialize_row(WINNING_NUMBER, wn) for wn in numbers],
            "draw_assignments": assignments,
            "portal_account": _portal_account(customer.portal_account_id),
        }

    @staticmethod
    def export_donor(donator_id: int) -> dict[str, Any]:
        """Export all data about one donor of the current organization, across all years.

        Args:
            donator_id: Donator id within the current organization's schema.

        Returns:
            JSON-compatible dict with envelope, donor master data and donated items.

        Raises:
            NotFoundError: If the donor does not exist in this organization.
        """
        session = get_current_org_session()
        donator = session.get(Donator, donator_id)
        if donator is None:
            raise NotFoundError(
                f"Donator with ID {donator_id} not found",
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
        }
