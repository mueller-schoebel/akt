"""Customer/address resolution for DrawAssignment.to_dict() (extracted for the 200-line file gate)."""

from typing import Any


def _format_address(street: str | None, postal_code: str | None, city: str | None) -> str | None:
    return f"{street or ''}, {postal_code or ''} {city or ''}".strip(", ") or None


def resolve_customer_and_address(assignment: Any) -> tuple[int | None, str | None, str | None]:
    """Resolve an assignment's (customer_id, customer_name, customer_address).

    ``winning_number`` is nullable, and the draw algorithm uses 0 as a "no
    winner" sentinel when the number pool is exhausted — both are treated
    as "no customer". The same number can belong to different customers in
    different years, so the lookup is year-scoped. Once `address_snapshot`
    is frozen (HAP-24), it — not the customer's possibly-since-changed live
    address — is what's shown, unless/until an accepted
    `pending_change_request` updates it.

    Args:
        assignment: The DrawAssignment to resolve.

    Returns:
        A `(customer_id, customer_name, customer_address)` tuple.
    """
    customer_id = None
    customer_name = None
    customer_address = None
    winning_num_obj = None

    if assignment.winning_number and assignment.draw_date:
        from app.core.shared.db.org_context import get_current_org_session
        from app.features.membership.customer.domain.models import WinningNumber

        winning_num_obj = (
            get_current_org_session()
            .query(WinningNumber)
            .filter_by(number=assignment.winning_number, year=assignment.draw_date.year)
            .first()
        )

    if winning_num_obj and winning_num_obj.customer:
        cust = winning_num_obj.customer
        customer_id = cust.id
        customer_name = cust.full_name
        if cust.street or cust.postal_code or cust.city:
            customer_address = _format_address(cust.street, cust.postal_code, cust.city)

    if assignment.address_snapshot:
        snap = assignment.address_snapshot
        customer_address = _format_address(
            snap.get("street"), snap.get("postal_code"), snap.get("city")
        )

    return customer_id, customer_name, customer_address
