"""Build a draw's DrawAssignment rows, applying customers' preferred delivery methods (HAP-44)."""

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.core.config.constants import DRAW_ASSIGNMENT_DELIVERY_METHOD_DEFAULT
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod


def build_draw_assignments(
    session: Session, draw_result_id: int, year: int, assignments: list[dict[str, Any]]
) -> list[DrawAssignment]:
    """Turn the draw algorithm's assignment dicts into unsaved DrawAssignment rows.

    Args:
        session: The org-scoped session (read-only here, for preferences).
        draw_result_id: The already-flushed DrawResult these rows belong to.
        year: The draw's year.
        assignments: The algorithm's `assignments` output.

    Returns:
        One DrawAssignment per entry; `delivery_method` is the winner's
        preference if valid for `year`, else the column default ("Versand").
    """
    # Keyed by Any: unassigned entries have winning_number None and simply miss.
    preferences: dict[Any, str] = preferred_delivery_methods_by_number(session, year)
    return [
        DrawAssignment(
            draw_result_id=draw_result_id,
            item_id=assignment["item_id"],
            draw_date=date(year, 12, assignment["day"]),
            winning_number=assignment.get("winning_number"),
            block_id=assignment.get("block_id"),
            quantity=assignment.get("quantity", 1),
            delivery_method=preferences.get(
                assignment.get("winning_number"), DRAW_ASSIGNMENT_DELIVERY_METHOD_DEFAULT
            ),
        )
        for assignment in assignments
    ]


def preferred_delivery_methods_by_number(session: Session, year: int) -> dict[int, str]:
    """Map each winning number of `year` to its customer's preferred delivery method.

    Only preferences naming one of `year`'s delivery methods (configured,
    or the defaults if none are) are included — a stale preference (e.g. a method the org dropped this year)
    falls back to the assignment column's own default instead of writing an
    unselectable value.

    Args:
        session: The org-scoped session.
        year: The draw's year.

    Returns:
        `{winning_number: delivery_method_name}` for numbers with a valid preference.
    """
    valid_names = set(DeliveryMethod.names_for_year(session, year))
    rows = (
        session.query(WinningNumber.number, Customer.preferred_delivery_method)
        .join(Customer, Customer.id == WinningNumber.customer_id)
        .filter(
            WinningNumber.year == year,
            Customer.preferred_delivery_method.in_(valid_names),
        )
        .all()
    )
    return dict(rows)
