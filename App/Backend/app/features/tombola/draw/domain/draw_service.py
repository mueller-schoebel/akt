"""Draw service for managing tombola draw/raffle operations."""

import time
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.metrics.business_metrics import draw_duration_seconds, draw_runs_total
from app.core.shared.db.lock_timeout import lock_rows
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import (
    AlreadyExistsError,
    NotFoundError,
    ValidationError,
)
from app.features.tombola.draw.domain.draw_algorithm import DrawAlgorithm
from app.features.tombola.draw.domain.draw_assignment_builder import (
    build_draw_assignments,
)
from app.features.tombola.draw.domain.draw_donator_day import (
    items_by_donator_day,
    raise_if_donator_days_conflict,
)
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_queries import DrawQueries
from app.features.tombola.draw.domain.draw_supersession import (
    current_draw,
    mark_superseded,
)
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


def execute_and_persist_draw(
    session: Session,
    algorithm: DrawAlgorithm,
    year: int,
    year_metadata: YearMetadata,
    items: list[dict[str, Any]],
    blocks: list[dict[str, Any]],
) -> DrawResult:
    """Run the draw algorithm and persist its results — no metrics recorded.

    Shared by `DrawService._execute_draw` (which adds request-scoped
    concerns: existing-draw/force check and `tombola_draw_runs_total` /
    `_duration_seconds` metrics) and demo-org seeding's `seed_draw`
    (AT-177), which deliberately skips those real-traffic metrics.
    """
    if not items:
        raise ValidationError(
            "No items found for this year. Cannot execute draw.",
            error_code="draw.no_items",
        )
    raise_if_donator_days_conflict(items)

    draw_results = algorithm.execute_draw(
        items=items,
        blocks=blocks,
        max_double_winners=year_metadata.max_double_winners,
        max_triple_winners=year_metadata.max_triple_winners,
        highest_winnumber=year_metadata.highest_ticket_number,
    )

    assignments = draw_results.get("assignments", [])
    draw_result = DrawResult(
        year=year,
        draw_at=datetime.now(UTC),
        total_items=len(items),
        total_assigned=sum(1 for a in assignments if a["winning_number"]),
        single_day_donator_ids=sorted(items_by_donator_day(items)),
    )
    mark_superseded(session, year)  # older draws stay as history
    session.add(draw_result)
    session.flush()

    session.add_all(build_draw_assignments(session, draw_result.id, year, assignments))

    session.commit()
    return draw_result


def year_has_draw(year: int, session: Session | None = None) -> bool:
    """Return whether any draw result exists for the given year.

    Cheap existence check, independent of DrawService (which also
    constructs a DrawAlgorithm) — for callers like item/block services
    that only need to know whether prize/block management should be
    locked (AT-146), not run or read a draw.

    Args:
        year: The tombola year.
        session: An org session to query; defaults to the current request's.
            Callers that receive an explicit session (bulk generation) pass it.
    """
    session = session or get_current_org_session()
    return (
        session.execute(select(DrawResult.id).filter_by(year=year).limit(1)).first()
        is not None
    )


class DrawService:
    """Service class for draw/raffle operations."""

    def __init__(self, seed: int | None = None):
        """Initialize DrawService with draw algorithm."""
        self.algorithm = DrawAlgorithm(seed=seed)

    def run_draw(self, year: int, force: bool = False) -> dict[str, Any]:
        """Execute a draw for the specified year.

        Records `tombola_draw_runs_total` (labelled `success` or the
        raised exception's `error_code`) and `tombola_draw_duration_seconds`
        for every attempt — see `app/core/metrics/business_metrics.py`.
        """
        start = time.monotonic()
        try:
            result = self._execute_draw(year, force)
        except (AlreadyExistsError, ValidationError) as exc:  # incl. LockTimeoutError
            draw_runs_total.labels(year=str(year), result=exc.error_code).inc()
            raise
        else:
            draw_runs_total.labels(year=str(year), result="success").inc()
            return result
        finally:
            draw_duration_seconds.labels(year=str(year)).observe(
                time.monotonic() - start
            )

    def _execute_draw(self, year: int, force: bool) -> dict[str, Any]:
        """Run the actual draw logic; see `run_draw` for the instrumented entry point."""
        session = get_current_org_session()

        # FOR UPDATE until the draw commits: customer deletions (lock_drawn_years,
        # #1043) and the year-lock guards (year_has_draw_locked, #1048) check
        # under FOR KEY SHARE on this row, so neither can interleave with the
        # draw (e.g. a deletion cascading away this year's numbers).
        locked = lock_rows(  # bounded wait, 409 draw.year_busy (#1049)
            session, select(YearMetadata).filter_by(year=year).with_for_update(),
            error_code="draw.year_busy", message="The year is busy; the draw did not start.",
        )
        year_metadata = locked[0] if locked else None
        # After the lock (#1047): a concurrent draw has committed, READ COMMITTED sees it.
        existing_draw = self.get_latest_draw(year)
        if existing_draw and not force:
            raise AlreadyExistsError(
                "Draw already exists for this year. Use force=True to re-run the draw.",
                error_code="draw.already_exists",
            )
        if not year_metadata:
            # AT-136: previously silently created defaults (100/0/0) here;
            # now the real enforcement point (frontend also disables the
            # button, but that's just UX — this is what actually blocks it).
            raise ValidationError(
                "Year metadata must be entered before a draw can be started.",
                error_code="draw.year_metadata_missing",
            )

        items = DrawQueries.get_items_for_year(year)
        blocks = DrawQueries.get_blocks_for_year(year)

        draw_result = execute_and_persist_draw(
            session, self.algorithm, year, year_metadata, items, blocks
        )
        return draw_result.to_dict(include_assignments=True)

    def get_latest_draw(self, year: int) -> dict[str, Any] | None:
        """Get the current (not superseded) draw result for the specified year."""
        draw_result = current_draw(get_current_org_session(), year)
        return draw_result.to_dict() if draw_result else None

    def get_all_draws(self, year: int) -> list[dict[str, Any]]:
        """Get all draw results for the specified year."""
        draw_results = (
            get_current_org_session()
            .execute(
                select(DrawResult)
                .filter_by(year=year)
                .order_by(DrawResult.draw_at.desc())
            )
            .scalars()
            .all()
        )

        return [dr.to_dict() for dr in draw_results]

    def get_draw_by_id(self, draw_id: int) -> dict[str, Any]:
        """Get a specific draw result by ID."""
        draw_result = get_current_org_session().get(DrawResult, draw_id)
        if not draw_result:
            raise NotFoundError("Draw result not found", error_code="draw.not_found")
        return draw_result.to_dict()


_default_draw_service: DrawService | None = None


def get_draw_service() -> DrawService:
    """Get the global DrawService instance."""
    global _default_draw_service
    if _default_draw_service is None:
        _default_draw_service = DrawService()
    return _default_draw_service


def set_draw_service(service: DrawService) -> None:
    """Set the global DrawService instance."""
    global _default_draw_service
    _default_draw_service = service
