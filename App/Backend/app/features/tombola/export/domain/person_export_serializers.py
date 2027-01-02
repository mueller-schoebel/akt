"""Serializers shared by the per-person export and the customer account export (Art. 15/20 DSGVO).

Both exports build their records here, from the column decisions in
`person_export_schema.py`, so that they hold the same data.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from app.core.shared.utils.utc_iso import utc_iso
from app.features.membership.customer.domain.models import WinningNumber
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import current_draw_ids
from app.features.tombola.export.domain.person_export_schema import (
    DRAW_ASSIGNMENT,
    PUSH_SUBSCRIPTION,
    WINNING_NUMBER,
    PersonExportTable,
)


def _value(raw: Any) -> Any:
    """Convert a column value into its JSON representation.

    Timestamps are stored in UTC without an offset; the offset is added here.
    """
    if isinstance(raw, datetime):
        return utc_iso(raw)
    if isinstance(raw, date):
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


def serialize_push_subscriptions(account_id: UUID) -> list[dict[str, Any]]:
    """Serialize an account's push subscriptions (no endpoints, no keys).

    Args:
        account_id: The CustomerAccount's id.

    Returns:
        One dict per subscription, oldest first.
    """
    subscriptions = (
        PushSubscription.query.filter_by(customer_account_id=account_id)
        .order_by(PushSubscription.created_at)
        .all()
    )
    return [serialize_row(PUSH_SUBSCRIPTION, s) for s in subscriptions]


def serialize_customer_prizes(session: Session, customer_id: int) -> dict[str, Any]:
    """Serialize a customer's winning numbers and the draw assignments for them.

    Args:
        session: Session of the customer's organization.
        customer_id: Customer id within that organization's schema.

    Returns:
        Dict with `winning_numbers` and `draw_assignments`, across all years.
    """
    numbers = (
        session.query(WinningNumber)
        .filter_by(customer_id=customer_id)
        .order_by(WinningNumber.year, WinningNumber.number)
        .all()
    )
    current_draws = set(session.scalars(current_draw_ids()))
    assignments: list[dict[str, Any]] = []
    for wn in numbers:
        rows = (
            session.query(DrawAssignment)
            .options(joinedload(DrawAssignment.item))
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
            entry["superseded"] = row.draw_result_id not in current_draws
            assignments.append(entry)
    return {
        "winning_numbers": [serialize_row(WINNING_NUMBER, wn) for wn in numbers],
        "draw_assignments": assignments,
    }


def serialize_single_day_draws(session: Session, donator_id: int) -> list[dict[str, Any]]:
    """List the draws that put all prizes of a donor on one day (#47), oldest first.

    Args:
        session: Session of the donor's organization.
        donator_id: Donator id within that organization's schema.
    """
    draws = (
        session.query(DrawResult)
        .filter(DrawResult.single_day_donator_ids.is_not(None))
        .order_by(DrawResult.draw_at, DrawResult.id)
    )
    return [
        {"year": draw.year, "draw_at": _value(draw.draw_at)}
        for draw in draws
        if donator_id in draw.single_day_donator_ids
    ]
