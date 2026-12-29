"""Ownership checks and serialization shared by the portal assignment services (HAP-23/44)."""

import uuid
from typing import Any, cast

from app.core.shared.exceptions import NotFoundError
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_supersession import is_current_draw


def load_owned_assignment(
    session, customer_account_id: uuid.UUID, assignment_id: int
) -> tuple[Customer, DrawAssignment]:
    """Return the calling account's Customer and one of its own assignments.

    Args:
        session: The org-scoped session.
        customer_account_id: The calling account's id.
        assignment_id: The DrawAssignment's id.

    Returns:
        The `(customer, assignment)` pair.

    Raises:
        NotFoundError: If either doesn't exist or the assignment isn't
            linked to that customer or its draw is superseded (`error_code="draw_assignment.not_found"`)
            — deliberately indistinguishable, so ids of other customers'
            assignments aren't probeable.
    """
    customer = session.query(Customer).filter_by(portal_account_id=customer_account_id).first()
    assignment = session.get(DrawAssignment, assignment_id) if customer else None
    if customer is None or assignment is None or not _belongs_to(session, assignment, customer):
        raise NotFoundError(
            "No assignment found for this account",
            error_code="draw_assignment.not_found",
        )
    return customer, assignment


def _belongs_to(session, assignment: DrawAssignment, customer: Customer) -> bool:
    if assignment.winning_number is None or not is_current_draw(session, assignment.draw_result_id):
        return False
    wn = (
        session.query(WinningNumber)
        .filter_by(
            number=assignment.winning_number,
            year=assignment.draw_date.year,
            customer_id=customer.id,
        )
        .first()
    )
    return wn is not None


def assignment_to_dict(assignment: DrawAssignment, customer: Customer) -> dict[str, Any]:
    """Serialize an assignment for the customer portal.

    Args:
        assignment: The DrawAssignment.
        customer: Its owning Customer (for the live address).

    Returns:
        The portal's assignment dict shape.
    """
    return {
        "id": assignment.id,
        "status": assignment.status,
        "delivery_method": assignment.delivery_method,
        "pending_change_request": assignment.pending_change_request,
        "item_name": assignment.item.name if assignment.item else None,
        "donor_name": assignment.item.donator.name if assignment.item and assignment.item.donator else None,
        "winning_number": assignment.winning_number,
        "year": cast(int, assignment.draw_date.year),
        "address": {
            "street": customer.street,
            "city": customer.city,
            "postal_code": customer.postal_code,
        },
    }
