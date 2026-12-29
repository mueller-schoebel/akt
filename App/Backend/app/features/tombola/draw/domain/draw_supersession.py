"""Which draw of a year counts: a re-draw supersedes the year's older draws.

A forced re-draw keeps the earlier ``DrawResult`` rows and their assignments
as history and marks them with ``superseded_at``. Everything that shows,
announces or exports prizes must read the current draw only, through the
helpers here. History views, year locks and privacy clean-ups deliberately
cover every draw and do not use them.
"""

from datetime import UTC, datetime

from sqlalchemy import Select, select, update
from sqlalchemy.orm import Session

from app.features.tombola.draw.domain.draw_model import DrawResult


def mark_superseded(session: Session, year: int) -> None:
    """Mark every current draw of ``year`` as superseded.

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
    """Subquery with the ids of all draws that are not superseded, for every year.

    Use as ``DrawAssignment.draw_result_id.in_(current_draw_ids())``.
    """
    return select(DrawResult.id).where(DrawResult.superseded_at.is_(None))


def current_draw(session: Session, year: int) -> DrawResult | None:
    """Return the current draw of ``year``, or ``None`` without a draw.

    Args:
        session: Session of the organization.
        year: The tombola year.
    """
    return (
        session.query(DrawResult)
        .filter(DrawResult.year == year, DrawResult.superseded_at.is_(None))
        .order_by(DrawResult.draw_at.desc(), DrawResult.id.desc())
        .first()
    )
