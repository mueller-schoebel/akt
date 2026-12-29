"""Business logic for a customer's per-org preferred delivery method (HAP-44)."""

import uuid
from datetime import date
from typing import Any, cast

from sqlalchemy import func

from app.core.shared.db.org_context import get_public_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.customer_portal.domain.portal_assignment_change_validator import (
    validate_delivery_method,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_supersession import current_draw_ids
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod


class DeliveryPreferenceService:
    """Read/set the calling account's preferred delivery method in one org."""

    @staticmethod
    def get_preference(customer_account_id: uuid.UUID, org_slug: str) -> dict[str, Any]:
        """Return the account's preferred delivery method plus the selectable options.

        Args:
            customer_account_id: The calling account's id.
            org_slug: The organization's public slug.

        Returns:
            `{preferred_delivery_method, available_methods}` — the preference
            is NULL if the account has no Customer row (or no preference) in
            this org; `available_methods` are the names for the org's options
            year (see `_options_year`), falling back to the defaults.
        """
        session = get_public_org_session(org_slug)
        try:
            customer = DeliveryPreferenceService._customer(session, customer_account_id)
            year = DeliveryPreferenceService._options_year(session)
            return {
                "preferred_delivery_method": (
                    customer.preferred_delivery_method if customer else None
                ),
                "available_methods": DeliveryMethod.names_for_year(session, year),
            }
        finally:
            session.close()

    @staticmethod
    def set_preference(
        customer_account_id: uuid.UUID, org_slug: str, delivery_method: str
    ) -> dict[str, Any]:
        """Store the preference and apply it to the customer's still-"offen" assignments.

        Non-"offen" assignments are left untouched: changing those needs a
        per-assignment change request reviewed by the organizer (HAP-23/24).

        Args:
            customer_account_id: The calling account's id.
            org_slug: The organization's public slug.
            delivery_method: The chosen delivery method's name.

        Returns:
            The same shape as `get_preference`, plus `applied_count` — how
            many "offen" assignments were switched to the new method.

        Raises:
            NotFoundError: If the account has no Customer row in this org yet,
                i.e. never claimed a number there (`error_code="customer.not_linked"`).
            ValidationError: If `delivery_method` isn't configured for the
                org's options year (`error_code="draw_assignment.delivery_method_invalid"`).
        """
        session = get_public_org_session(org_slug)
        try:
            customer = DeliveryPreferenceService._customer(session, customer_account_id)
            if customer is None:
                raise NotFoundError(
                    "No customer linked to this account in this organization",
                    error_code="customer.not_linked",
                )
            year = DeliveryPreferenceService._options_year(session)
            validate_delivery_method(session, year, delivery_method)

            customer.preferred_delivery_method = delivery_method
            applied_count = 0
            for assignment in DeliveryPreferenceService._open_assignments(session, customer):
                if assignment.delivery_method != delivery_method:
                    assignment.delivery_method = delivery_method
                    applied_count += 1
            session.commit()
        finally:
            session.close()

        result = DeliveryPreferenceService.get_preference(customer_account_id, org_slug)
        result["applied_count"] = applied_count
        return result

    @staticmethod
    def validate(org_slug: str, delivery_method: str) -> None:
        """Check a delivery method name without storing anything.

        Lets the claim route reject an invalid preference *before* the
        claim itself commits, so a claim never half-succeeds.

        Args:
            org_slug: The organization's public slug.
            delivery_method: The delivery method's name.

        Raises:
            ValidationError: If `delivery_method` isn't configured for the
                org's options year (`error_code="draw_assignment.delivery_method_invalid"`).
        """
        session = get_public_org_session(org_slug)
        try:
            year = DeliveryPreferenceService._options_year(session)
            validate_delivery_method(session, year, delivery_method)
        finally:
            session.close()

    @staticmethod
    def _customer(session, customer_account_id: uuid.UUID) -> Customer | None:
        return cast(
            Customer | None,
            session.query(Customer).filter_by(portal_account_id=customer_account_id).first(),
        )

    @staticmethod
    def _options_year(session) -> int:
        """Return the most recent year with configured delivery methods, else the current year.

        Not simply the current year: an org may have configured a year's
        delivery methods for an upcoming calendar only. With none at all,
        the current year's defaults apply (see `DeliveryMethod.names_for_year`).
        """
        return session.query(func.max(DeliveryMethod.year)).scalar() or date.today().year

    @staticmethod
    def _open_assignments(session, customer: Customer) -> list[DrawAssignment]:
        numbers = session.query(WinningNumber).filter_by(customer_id=customer.id).all()
        assignments: list[DrawAssignment] = []
        for wn in numbers:
            assignments.extend(
                session.query(DrawAssignment)
                .filter(
                    DrawAssignment.winning_number == wn.number,
                    DrawAssignment.draw_date.between(date(wn.year, 1, 1), date(wn.year, 12, 31)),
                    DrawAssignment.status == "offen",
                    DrawAssignment.draw_result_id.in_(current_draw_ids()),
                )
                .all()
            )
        return assignments
