"""Delivery status per Advent-calendar day for the org-admin dashboard (#1098, spec O4).

Answers "on which door days are prizes still open or problematic": units of
the year's latest draw, summed per ``draw_date`` day and assignment status.
Every query is a SUM over the calling org's own schema; no winning numbers,
customers or prizes leave this module.

Rules shared with the KPI row (#1097):

* Units, not rows: ``SUM(quantity)``.
* Only the year's latest ``DrawResult`` (see ``latest_draw_result_id``), so a
  forced re-draw is not counted twice.
* Assignments without a winner are no delivery (nothing to hand out). They
  default to status ``offen`` and would inflate "open", so they stay out of
  the status buckets and are reported as one total, ``unassigned_units``
  (the same figure as in the KPI row).
"""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.features.membership.organization.domain.org_progress_service import (
    latest_draw_result_id,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_assignment_service import ASSIGNMENT_STATUSES

#: The Advent calendar's door days; the draw algorithm distributes over 1-24.
ADVENT_DAYS = range(1, 25)


class OrgDeliveryByDayService:
    """Computes the dashboard's delivery-status-per-day chart for one org and year."""

    @staticmethod
    def get_delivery_by_day(session: Session, year: int) -> dict[str, Any]:
        """Sum the latest draw's units per door day and assignment status.

        Args:
            session: The current request's org-scoped session.
            year: The tombola year.

        Returns:
            A dict with ``year``, ``has_draw``, ``days`` (always 24 entries,
            one per door day:
            ``{"day": n, "offen": units, "verteilt": units, "problem": units}``)
            and ``unassigned_units`` (units without a winner, not in ``days``).
            Rows with a status outside ``ASSIGNMENT_STATUSES`` or a day
            outside 1-24 are not counted.
        """
        days = {day: dict.fromkeys(ASSIGNMENT_STATUSES, 0) for day in ADVENT_DAYS}
        unassigned_units = 0

        draw_id = latest_draw_result_id(session, year)
        if draw_id is not None:
            rows = session.execute(
                select(
                    DrawAssignment.draw_date,
                    DrawAssignment.status,
                    DrawAssignment.winning_number.is_(None),
                    func.sum(DrawAssignment.quantity),
                )
                .where(DrawAssignment.draw_result_id == draw_id)
                .group_by(
                    DrawAssignment.draw_date,
                    DrawAssignment.status,
                    DrawAssignment.winning_number.is_(None),
                )
            ).all()
            for draw_date, status, without_winner, units in rows:
                if without_winner:
                    unassigned_units += int(units)
                elif draw_date.day in days and status in ASSIGNMENT_STATUSES:
                    days[draw_date.day][status] += int(units)

        return {
            "year": year,
            "has_draw": draw_id is not None,
            "days": [{"day": day, **counts} for day, counts in days.items()],
            "unassigned_units": unassigned_units,
        }
