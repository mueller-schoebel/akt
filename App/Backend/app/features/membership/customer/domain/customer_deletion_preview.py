"""What deleting a customer would do, for the confirmation dialog.

Reads only. The decision itself is made again, under lock, by
``customer_deletion.delete_or_anonymize_customer``.
"""

from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from app.core.shared.exceptions import NotFoundError
from app.features.membership.customer.domain.customer_deletion import DeletionOutcome
from app.features.membership.customer.domain.customer_drawn_years import drawn_years
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import current_draw_ids

#: Assignment status of a prize that has reached its winner.
_HANDED_OUT = "verteilt"


def _open_prizes(session: Session, customer_id: int) -> int:
    """Prizes of the current draws on the customer's numbers that are not handed out."""
    numbers = select(WinningNumber.year, WinningNumber.number).where(
        WinningNumber.customer_id == customer_id
    )
    query = (
        select(func.count(DrawAssignment.id))
        .join(DrawResult, DrawAssignment.draw_result_id == DrawResult.id)
        .where(
            DrawResult.id.in_(current_draw_ids()),
            tuple_(DrawResult.year, DrawAssignment.winning_number).in_(numbers),
            DrawAssignment.status != _HANDED_OUT,
        )
    )
    return session.execute(query).scalar_one()


def preview_customer_deletion(session: Session, customer_id: int) -> dict[str, DeletionOutcome | int]:
    """Say whether a delete removes or anonymizes the customer, and what is still open.

    Args:
        session: Session of the organization.
        customer_id: The customer.

    Returns:
        ``outcome`` (``"deleted"`` or ``"anonymized"``) and ``open_prizes``.

    Raises:
        NotFoundError: If the customer does not exist
            (``error_code="customer.not_found"``).
    """
    if session.get(Customer, customer_id) is None:
        raise NotFoundError("Customer not found", error_code="customer.not_found")
    outcome: DeletionOutcome = "anonymized" if drawn_years(session, customer_id) else "deleted"
    return {"outcome": outcome, "open_prizes": _open_prizes(session, customer_id)}
