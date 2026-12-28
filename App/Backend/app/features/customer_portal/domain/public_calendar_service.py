"""Domain service backing the public (unauthenticated) Advent-calendar view."""

from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import joinedload

from app.core.shared.calendar_clock import CalendarClock
from app.core.shared.db.org_context import get_public_org_session
from app.core.shared.exceptions import NotFoundError
from app.features.customer_portal.domain.demo_calendar_clock_service import (
    DemoCalendarClockService,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


class PublicCalendarService:
    """Builds the public, PII-free door list for a given org and year."""

    @staticmethod
    def get_calendar(org_slug: str, year: int | None = None) -> list[dict]:
        """Return the 24-door public calendar for an organization and year.

        Args:
            org_slug: The organization's public slug.
            year: The Advent-calendar year to display. Defaults to the real
                current year (HAP-20) — the public API no longer lets a
                caller request an arbitrary year; this parameter exists so
                tests can still pin a specific year deterministically.

        Returns:
            A list of 24 dicts, one per door (`day` 1-24), in day order.
            Locked doors (`locked: True`) carry no other keys. Open doors
            (`locked: False`) additionally carry a `prizes` list of
            `{sponsor_name, item_name, winning_number}` dicts — empty if
            nothing has been drawn yet for that day, or if only the "no
            winner" sentinel (`winning_number == 0`) was drawn. Only
            assignments belonging to the latest `DrawResult` for the year
            are considered, so a corrective re-draw never surfaces a
            superseded winning number. Never includes any customer field.

        Raises:
            NotFoundError: If `org_slug` doesn't resolve to an organization
                (`error_code="organization.not_found"`), or the organization
                has no data for `year` (`error_code="calendar.year_not_found"`).
        """
        if year is None:
            year = datetime.now(UTC).year

        session = get_public_org_session(org_slug)
        try:
            year_metadata = session.query(YearMetadata).filter_by(year=year).first()
            if year_metadata is None:
                raise NotFoundError(
                    f"No calendar data for year {year}",
                    error_code="calendar.year_not_found",
                )

            simulated_date = DemoCalendarClockService.get_simulated_date_from_session(
                session
            )
            open_count = CalendarClock.get_open_door_count(
                year, simulated_date=simulated_date
            )

            latest_draw_result = (
                session.query(DrawResult)
                .filter_by(year=year)
                .order_by(DrawResult.draw_at.desc())
                .first()
            )

            prizes_by_day: dict[int, list[dict]] = defaultdict(list)
            if latest_draw_result is not None:
                assignments = (
                    session.query(DrawAssignment)
                    .options(
                        joinedload(DrawAssignment.item).joinedload(Item.donator)
                    )
                    .filter(
                        DrawAssignment.draw_result_id == latest_draw_result.id
                    )
                    .all()
                )
                for assignment in assignments:
                    if not assignment.winning_number:
                        # 0/None is the draw algorithm's "pool exhausted, no
                        # winner assigned" sentinel — omit it entirely.
                        continue
                    prizes_by_day[assignment.draw_date.day].append(
                        {
                            "sponsor_name": assignment.item.donator.name
                            if assignment.item and assignment.item.donator
                            else None,
                            "item_name": assignment.item.name
                            if assignment.item
                            else None,
                            "winning_number": assignment.winning_number,
                        }
                    )

            doors: list[dict[str, Any]] = []
            for day in range(1, 25):
                if day > open_count:
                    doors.append({"day": day, "locked": True})
                    continue

                doors.append(
                    {
                        "day": day,
                        "locked": False,
                        "prizes": prizes_by_day.get(day, []),
                    }
                )
            return doors
        finally:
            session.close()
