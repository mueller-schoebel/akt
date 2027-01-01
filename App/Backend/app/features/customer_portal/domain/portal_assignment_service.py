"""Business logic for a customer's own prize assignments (HAP-23)."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import and_, or_

from app.core.shared.db.org_context import get_public_org_session
from app.core.shared.exceptions import ValidationError
from app.features.customer_portal.domain.portal_assignment_access import (
    assignment_to_dict,
    load_owned_assignment,
)
from app.features.customer_portal.domain.portal_assignment_change_validator import (
    extract_submitted_fields,
    validate_submitted_fields,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_supersession import current_draw_ids
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod


class PortalAssignmentService:
    """Read and update the calling CustomerAccount's own DrawAssignments."""

    @staticmethod
    def list_delivery_methods(org_slug: str, year: int) -> list[dict[str, Any]]:
        """Return the org's configured delivery methods for a year.

        Args:
            org_slug: The organization's public slug.
            year: The Advent-calendar year.

        Returns:
            A list of delivery-method dicts (see `DeliveryMethod.to_dict`), or
            the unpersisted defaults if the org has none for `year`.
        """
        session = get_public_org_session(org_slug)
        try:
            methods = (
                session.query(DeliveryMethod)
                .filter_by(year=year)
                .order_by(DeliveryMethod.is_default.desc(), DeliveryMethod.name)
                .all()
            )
            if methods:
                return [m.to_dict() for m in methods]
            # Nothing configured for this year yet: offer the defaults the
            # admin endpoint would create, with synthetic negative ids
            # (never persisted — see DeliveryMethod.names_for_year).
            return [
                {"id": -(index + 1), "year": year, "name": name, "is_default": True}
                for index, name in enumerate(DeliveryMethod.names_for_year(session, year))
            ]
        finally:
            session.close()

    @staticmethod
    def list_my_assignments(
        customer_account_id: uuid.UUID, org_slug: str
    ) -> list[dict[str, Any]]:
        """List every DrawAssignment linked to the calling account in one org.

        The link is indirect: `Customer.portal_account_id` -> `WinningNumber`
        (year-scoped) -> `DrawAssignment.winning_number`/`draw_date.year`.
        Only the current draw of each year counts (see `draw_supersession`).

        Args:
            customer_account_id: The calling account's id.
            org_slug: The organization's public slug.

        Returns:
            A list of assignment dicts with status, delivery method, address,
            item name, and any unresolved pending change request.
        """
        session = get_public_org_session(org_slug)
        try:
            customer = (
                session.query(Customer)
                .filter_by(portal_account_id=customer_account_id)
                .first()
            )
            if customer is None:
                return []

            numbers = [
                (wn.number, wn.year)
                for wn in session.query(WinningNumber)
                .filter_by(customer_id=customer.id)
                .all()
            ]
            if not numbers:
                return []

            # (number, year) pairs, not bare numbers: a ticket number is only
            # unique per year, so filtering on number alone (then narrowing
            # in Python) would pull other customers' same-number-different-
            # year rows out of the DB before discarding them — narrow in SQL
            # instead so the query itself is the ownership boundary.
            year_matches = or_(
                *(
                    and_(
                        DrawAssignment.winning_number == number,
                        DrawAssignment.draw_date.between(date(year, 1, 1), date(year, 12, 31)),
                    )
                    for number, year in numbers
                )
            )
            assignments = (
                session.query(DrawAssignment)
                .filter(year_matches, DrawAssignment.draw_result_id.in_(current_draw_ids()))
                .all()
            )
            return [assignment_to_dict(a, customer) for a in assignments]
        finally:
            session.close()

    @staticmethod
    def propose_change(
        customer_account_id: uuid.UUID,
        org_slug: str,
        assignment_id: int,
        changes: dict[str, Any],
    ) -> dict[str, Any]:
        """Apply or propose a delivery-method/address change for one assignment.

        `delivery_method` is per-assignment: it applies directly while this
        assignment's `status == "offen"`, otherwise it's stored as a
        `pending_change_request` for organizer accept/reject (HAP-24). The
        address fields (`street`/`city`/`postal_code`) live on the shared
        `Customer` row, not per-assignment — applying them directly here
        would silently change the shipping address of a *different*,
        possibly already-`"verteilt"` assignment for the same customer, so
        they always go through `pending_change_request` regardless of this
        assignment's own status (a correction to the design spec's original
        rule, which only accounted for the per-assignment `delivery_method`).

        Args:
            customer_account_id: The calling account's id (for ownership).
            org_slug: The organization's public slug.
            assignment_id: The DrawAssignment's id.
            changes: A subset of `{delivery_method, street, city, postal_code}`.

        Returns:
            The updated assignment dict.

        Raises:
            NotFoundError: If the assignment doesn't exist or isn't linked to
                the calling account (`error_code="draw_assignment.not_found"`).
            ValidationError: If the assignment is already "verteilt" — there
                is nothing left to change (`error_code="draw_assignment.already_distributed"`,
                HAP-44) — or see `portal_assignment_change_validator.validate_submitted_fields`.
        """
        session = get_public_org_session(org_slug)
        try:
            customer, assignment = load_owned_assignment(
                session, customer_account_id, assignment_id
            )
            if assignment.status == "verteilt":
                raise ValidationError(
                    "This prize has already been distributed",
                    error_code="draw_assignment.already_distributed",
                )

            submitted = extract_submitted_fields(changes)
            validate_submitted_fields(session, assignment.draw_date.year, submitted)

            if assignment.status == "offen" and "delivery_method" in submitted:
                assignment.delivery_method = submitted.pop("delivery_method")

            # Whatever's left (a non-"offen" delivery_method and/or any
            # address field) is deferred to organizer review rather than
            # applied — see the docstring's note on why address changes
            # never apply directly.
            if submitted:
                submitted["requested_at"] = datetime.now(UTC).isoformat()
                assignment.pending_change_request = submitted

            session.commit()
            session.refresh(assignment)
            return assignment_to_dict(assignment, customer)
        finally:
            session.close()
