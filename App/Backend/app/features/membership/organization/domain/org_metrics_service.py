"""Usage counts per organization and week for the Super-Admin metrics page.

Reads only the shared ``organizations`` and ``usage_events`` tables; no org
schema is opened. Rules from
``Docs/documentation/specs/requirements/business-dashboards/README.md`` are
applied here, never in the client:

- Only event types listed in ``WEEKLY_METRICS`` are reported. A new event type
  stays invisible until someone decides how it may be shown.
- Customer counts of 1 to ``MIN_GROUP_SIZE - 1`` in a week are withheld
  (``None``), and so is the total that would reveal them.
- Logins often belong to a single person, so they are reported as a class over
  ``LOGIN_WINDOW_DAYS`` and count neither as weekly figure nor as last action.
- Exports are counted exactly, like the organization's other actions, and only
  since the event type exists: earlier weeks read 0.
- Demo organizations are left out (decision F1), as are soft-deleted ones.

Withholding applies to this view only. Other Super-Admin views show exact
figures on purpose (organization list, platform totals; maintainer decision
2026-12-29), so it is no guarantee that a figure is unknown to the reader.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, cast
from uuid import UUID

from sqlalchemy import func, select

from app import db
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.membership.organization.domain.usage_event_model import UsageEvent
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_CUSTOMER_CREATED,
    EVENT_DONATOR_CREATED,
    EVENT_DRAW_STARTED,
    EVENT_EXPORT_CREATED,
    EVENT_ITEM_CREATED,
    EVENT_LOGIN,
)

WEEK_COUNT = 12
LOGIN_WINDOW_DAYS = 30
MIN_GROUP_SIZE = 5


@dataclass(frozen=True)
class WeeklyMetric:
    """One event type reported per week.

    Attributes:
        event_type: The ``usage_events.event_type`` counted.
        min_group_size: Smallest non-zero count that may be shown exactly.
    """

    event_type: str
    min_group_size: int = 1


WEEKLY_METRICS = (
    WeeklyMetric(EVENT_DRAW_STARTED),
    WeeklyMetric(EVENT_ITEM_CREATED),
    WeeklyMetric(EVENT_DONATOR_CREATED),
    WeeklyMetric(EVENT_CUSTOMER_CREATED, min_group_size=MIN_GROUP_SIZE),
    WeeklyMetric(EVENT_EXPORT_CREATED),
)
_WEEKLY_EVENT_TYPES = [metric.event_type for metric in WEEKLY_METRICS]


class OrgMetricsService:
    """Computes the per-organization figures of the Super-Admin metrics page."""

    @staticmethod
    def get_organization_metrics(now: datetime | None = None) -> dict[str, Any]:
        """Count usage events per live, non-demo organization and calendar week.

        Args:
            now: The current UTC time; its week is the last (incomplete) one.
                Defaults to the system clock.

        Returns:
            A dict with ``weeks`` (``WEEK_COUNT`` ISO dates of Mondays, UTC,
            oldest first), ``min_group_size``, ``login_window_days`` and
            ``organizations`` sorted by name. Each organization has ``id``,
            ``name``, ``last_action_week`` (Monday of its newest reported
            event, or ``None``), ``login_class`` and ``metrics``: per event
            type ``weeks`` (aligned with the top-level ``weeks``) and
            ``total``, where ``None`` means withheld.
        """
        now = now or datetime.now(UTC)
        weeks = _week_starts(now)
        organizations = db.session.execute(
            select(Organization.id, Organization.name)
            .where(Organization.is_demo.is_(False), Organization.deleted_at.is_(None))
            .order_by(func.lower(Organization.name), Organization.id)
        ).all()
        weekly_counts = _weekly_counts(weeks[0])
        last_actions = _last_action_weeks()
        logins = _login_counts(now - timedelta(days=LOGIN_WINDOW_DAYS))

        return {
            "weeks": [week.isoformat() for week in weeks],
            "min_group_size": MIN_GROUP_SIZE,
            "login_window_days": LOGIN_WINDOW_DAYS,
            "organizations": [
                {
                    "id": str(org_id),
                    "name": name,
                    "last_action_week": last_actions.get(org_id),
                    "login_class": login_class(logins.get(org_id, 0)),
                    "metrics": {
                        metric.event_type: _series(
                            metric, weeks, weekly_counts[org_id, metric.event_type]
                        )
                        for metric in WEEKLY_METRICS
                    },
                }
                for org_id, name in organizations
            ],
        }


def login_class(count: int) -> str:
    """Return the class (``0``, ``1-5``, ``6-20``, ``>20``) a login count falls into."""
    if count == 0:
        return "0"
    if count <= 5:
        return "1-5"
    return "6-20" if count <= 20 else ">20"


def _week_starts(now: datetime) -> list[date]:
    """Return the Mondays of the last ``WEEK_COUNT`` weeks, oldest first."""
    monday = now.date() - timedelta(days=now.weekday())
    return [monday - timedelta(weeks=offset) for offset in reversed(range(WEEK_COUNT))]


def _series(metric: WeeklyMetric, weeks: list[date], counts: dict[date, int]) -> dict[str, Any]:
    """Zero-fill one metric's weeks and withhold counts below its minimum group size."""
    exact = [counts.get(week, 0) for week in weeks]
    shown = [None if 0 < count < metric.min_group_size else count for count in exact]
    return {"total": None if None in shown else sum(exact), "weeks": shown}


def _weekly_counts(first_week: date) -> defaultdict[tuple[UUID, str], dict[date, int]]:
    """Count the reported event types per organization, type and week since ``first_week``."""
    start = datetime(first_week.year, first_week.month, first_week.day, tzinfo=UTC)
    week = func.date_trunc("week", UsageEvent.created_at)
    rows = db.session.execute(
        select(UsageEvent.org_id, UsageEvent.event_type, week, func.count())
        .where(UsageEvent.created_at >= start, UsageEvent.event_type.in_(_WEEKLY_EVENT_TYPES))
        .group_by(UsageEvent.org_id, UsageEvent.event_type, week)
    ).all()
    counts: defaultdict[tuple[UUID, str], dict[date, int]] = defaultdict(dict)
    for org_id, event_type, week_start, count in rows:
        counts[org_id, event_type][week_start.date()] = count
    return counts


def _last_action_weeks() -> dict[UUID, str]:
    """Return the Monday (ISO date) of each organization's newest reported event."""
    rows = db.session.execute(
        select(
            UsageEvent.org_id, func.date_trunc("week", func.max(UsageEvent.created_at))
        )
        .where(UsageEvent.event_type.in_(_WEEKLY_EVENT_TYPES))
        .group_by(UsageEvent.org_id)
    ).all()
    return {org_id: week_start.date().isoformat() for org_id, week_start in rows}


def _login_counts(since: datetime) -> dict[UUID, int]:
    """Count logins per organization since ``since``; only for :func:`login_class`."""
    rows = db.session.execute(
        select(UsageEvent.org_id, func.count())
        .where(UsageEvent.event_type == EVENT_LOGIN, UsageEvent.created_at >= since)
        .group_by(UsageEvent.org_id)
    ).all()
    return dict(cast("list[tuple[UUID, int]]", rows))
