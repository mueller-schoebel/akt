"""Which draw of a year counts: a re-draw supersedes the year's older draws.

A forced re-draw keeps the earlier ``DrawResult`` rows and their assignments
as history and marks them with ``superseded_at``. Everything that shows,
announces or exports prizes must read the current draw only, through the
helpers here. History views, year locks and privacy clean-ups deliberately
cover every draw and do not use them. Data subject access exports (Art. 15/20
GDPR) cover every draw too, and use ``current_draw_ids`` only to mark the
superseded assignments.
"""

from datetime import UTC, datetime

from sqlalchemy import Select, func, select, update
from sqlalchemy.orm import Session

from app.features.tombola.draw.domain.draw_model import DrawResult


def mark_superseded(session: Session, year: int) -> None:
    """Mark every unmarked draw of ``year`` as superseded.

    Call it right before adding the new draw, in the same transaction, so
    that both become visible together. The caller commits.

    Args:
        session: Session of the organization.
        year: The tombola year that is being drawn again.
    """
    session.execute(
        update(DrawResult)
        .where(DrawResult.year == year, DrawResult.superseded_at.is_(None))
        .values(superseded_at=datetime.now(UTC).replace(tzinfo=None))
    )


def current_draw_ids() -> Select[tuple[int]]:
    """Subquery with the id of each year's current draw, at most one per year.

    The one rule for "current": the newest draw (``draw_at``, then ``id``)
    among those not marked. The marker alone is not enough, because an app
    version that does not know it can store a re-draw without marking the
    older ones (between migration and release, or after a rollback).

    Use as ``DrawAssignment.draw_result_id.in_(current_draw_ids())``.
    """
    ranked = (
        select(
            DrawResult.id,
            func.row_number()
            .over(
                partition_by=DrawResult.year,
                order_by=(DrawResult.draw_at.desc(), DrawResult.id.desc()),
            )
            .label("position"),
        )
        .where(DrawResult.superseded_at.is_(None))
        .subquery()
    )
    return select(ranked.c.id).where(ranked.c.position == 1)


def current_draw(session: Session, year: int) -> DrawResult | None:
    """Return the current draw of ``year``, or ``None`` without a draw.

    Args:
        session: Session of the organization.
        year: The tombola year.
    """
    return (
        session.query(DrawResult)
        .filter(DrawResult.year == year, DrawResult.id.in_(current_draw_ids()))
        .first()
    )


def is_current_draw(session: Session, draw_result_id: int) -> bool:
    """Return whether the draw is its year's current draw.

    Args:
        session: Session of the organization.
        draw_result_id: Id of the draw, e.g. ``DrawAssignment.draw_result_id``.
    """
    return (
        session.query(DrawResult.id)
        .filter(DrawResult.id == draw_result_id, DrawResult.id.in_(current_draw_ids()))
        .first()
        is not None
    )
