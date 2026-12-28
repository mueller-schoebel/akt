"""Year-progress KPIs for the org-admin dashboard (#1097, spec O1-O3).

Answers "how far along are we this year": prizes recorded (positions, units,
value), units drawn, and the delivery rate. Every query is a COUNT/SUM over
the calling org's own schema; no row-level data leaves this module.

Draw figures come from the year's latest ``DrawResult`` only (filtered by
``DrawResult.year``, not ``DrawAssignment.draw_date``): a forced re-draw keeps
the earlier result and its assignments, so counting all of them would double
the numbers.
"""

from typing import Any

from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.orm import Session

from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item

DELIVERED_STATUS = "verteilt"


class OrgProgressService:
    """Computes the dashboard's KPI row for one org and year."""

    @staticmethod
    def get_progress(session: Session, year: int) -> dict[str, Any]:
        """Compute the year-progress KPIs.

        Args:
            session: The current request's org-scoped session.
            year: The tombola year.

        Returns:
            A dict with ``year``, ``item_count`` (prize positions),
            ``unit_count`` (``SUM(quantity)``), ``total_value``
            (``SUM(unit_price * quantity)``), ``has_draw``, ``drawn_units``
            (units with a winner), ``unassigned_units`` (units without a
            winner), ``delivered_units`` (units with a winner and status
            ``verteilt``) and ``delivery_rate`` (``delivered_units /
            drawn_units`` as a 0..1 ratio, ``None`` if no unit has a winner).
        """
        item_count, unit_count, total_value = session.execute(
            select(
                func.count(Item.id),
                func.coalesce(func.sum(Item.quantity), 0),
                func.coalesce(func.sum(Item.unit_price * Item.quantity), 0),
            ).where(Item.year == year)
        ).one()

        latest_draw_id = latest_draw_result_id(session, year)

        drawn = unassigned = delivered = 0
        if latest_draw_id is not None:
            drawn, unassigned, delivered = _assignment_sums(session, latest_draw_id)

        return {
            "year": year,
            "item_count": int(item_count),
            "unit_count": int(unit_count),
            "total_value": float(total_value),
            "has_draw": latest_draw_id is not None,
            "drawn_units": drawn,
            "unassigned_units": unassigned,
            "delivered_units": delivered,
            "delivery_rate": delivered / drawn if drawn else None,
        }


def latest_draw_result_id(session: Session, year: int) -> int | None:
    """Return the id of the year's newest ``DrawResult``, or ``None`` without a draw.

    A forced re-draw keeps the earlier result and its assignments, so dashboard
    figures must read only the newest one (``draw_at DESC``, then ``id DESC``
    for draws with the same timestamp).
    """
    return session.execute(
        select(DrawResult.id)
        .where(DrawResult.year == year)
        .order_by(DrawResult.draw_at.desc(), DrawResult.id.desc())
        .limit(1)
    ).scalar()


def _assignment_sums(session: Session, draw_result_id: int) -> tuple[int, int, int]:
    """Sum assignment units of one draw: with winner, without winner, delivered."""
    has_winner = DrawAssignment.winning_number.isnot(None)

    def _units(condition: ColumnElement[bool]) -> ColumnElement[Any]:
        """``SUM(quantity)`` over the assignments matching ``condition``."""
        return func.coalesce(
            func.sum(case((condition, DrawAssignment.quantity), else_=0)), 0
        )

    drawn, unassigned, delivered = session.execute(
        select(
            _units(has_winner),
            _units(DrawAssignment.winning_number.is_(None)),
            _units(has_winner & (DrawAssignment.status == DELIVERED_STATUS)),
        ).where(DrawAssignment.draw_result_id == draw_result_id)
    ).one()
    return int(drawn), int(unassigned), int(delivered)
