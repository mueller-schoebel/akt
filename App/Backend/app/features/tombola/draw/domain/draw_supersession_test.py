"""Tests for the shared definition of a year's current draw."""

from datetime import datetime

from sqlalchemy import select

from app.core.shared.db.org_engine import get_org_session
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import (
    current_draw,
    current_draw_ids,
    is_current_draw,
    mark_superseded,
)

FIRST = datetime(2025, 11, 1)
SECOND = datetime(2025, 11, 2)


def test_every_helper_picks_the_newest_unmarked_draw_of_each_year(app, test_organization):
    """Several unmarked draws of a year still yield exactly one current draw."""
    with app.app_context():
        session = get_org_session(test_organization["id"])
        newest_time = DrawResult(year=2025, draw_at=SECOND)
        tie_winner = DrawResult(year=2025, draw_at=SECOND)
        older = DrawResult(year=2025, draw_at=FIRST)
        marked = DrawResult(
            year=2025, draw_at=datetime(2025, 11, 3), superseded_at=datetime(2025, 11, 4)
        )
        other_year = DrawResult(year=2024, draw_at=FIRST)
        draws = [newest_time, tie_winner, older, marked, other_year]
        for draw in draws:
            session.add(draw)
            session.flush()

        current = select(DrawResult.id).where(DrawResult.id.in_(current_draw_ids()))
        ids = set(session.execute(current).scalars())

        assert ids == {tie_winner.id, other_year.id}
        assert {d.id for d in draws if is_current_draw(session, d.id)} == ids
        assert current_draw(session, 2025).id == tie_winner.id
        assert current_draw(session, 2024).id == other_year.id
        assert current_draw(session, 2023) is None

        mark_superseded(session, 2025)
        session.expire_all()
        assert current_draw(session, 2025) is None
        assert newest_time.superseded_at is not None
        assert older.superseded_at is not None
        session.rollback()
        session.close()
