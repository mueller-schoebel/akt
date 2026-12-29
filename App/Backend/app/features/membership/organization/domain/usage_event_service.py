"""UsageEventService — logging and aggregation for AT-154's usage analytics.

First slice of the ticket's grobkonzept: a fixed, small set of event types
(draw started, item/donor/customer created, export, login) rather than a
configurable event taxonomy — expand `EVENT_TYPES` as more are needed.
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID

from flask import Flask
from sqlalchemy import func, select

from app import db
from app.features.membership.organization.domain.platform_org_states_service import (
    count_organization_states,
    non_demo_org_ids,
)
from app.features.membership.organization.domain.usage_event_model import UsageEvent

logger = logging.getLogger(__name__)

# 12 months, per the accepted default retention period (data-minimization —
# raw per-event rows aren't kept indefinitely; only the fact that events
# happened, not who triggered them, is stored at all).
RETENTION = timedelta(days=365)

EVENT_DRAW_STARTED = "draw.started"
EVENT_ITEM_CREATED = "item.created"
EVENT_DONATOR_CREATED = "donator.created"
EVENT_CUSTOMER_CREATED = "customer.created"
EVENT_LOGIN = "auth.login"
EVENT_EXPORT_CREATED = "export.created"


class UsageEventService:
    """Fire-and-forget event logging plus Super-Admin aggregation."""

    @staticmethod
    def log(event_type: str, org_id: UUID, year: int | None = None) -> None:
        """Record one usage event, swallowing any failure.

        Deliberately never raises: a usage-analytics write must not be able
        to break the real feature request it's attached to (draw execution,
        item creation, login, ...). Uses the shared-schema `db.session`
        directly (not `get_current_org_session()`) since `usage_events`
        lives in the shared schema, not any org's own schema.

        Args:
            event_type: One of the `EVENT_*` constants.
            org_id: The organization the event happened in.
            year: The tombola year, if the event is year-scoped.
        """
        try:
            db.session.add(UsageEvent(event_type=event_type, org_id=org_id, year=year))
            db.session.commit()
        except Exception:
            db.session.rollback()
            logger.warning("Failed to log usage event %s for org %s", event_type, org_id, exc_info=True)

    @staticmethod
    def get_platform_usage_stats() -> dict[str, Any]:
        """Aggregate usage events for the Super-Admin dashboard.

        Events of demo organizations are left out of every figure (F1, #1099);
        the demo organizations themselves are counted in
        ``organization_states["demo"]``.

        Returns:
            A dict with `active_organizations` (live non-demo orgs with at
            least one event in the retention window, same as
            `organization_states["active"]`), `events_by_type` (counts per
            event type), `draws_per_month` (`draw.started` counts for exactly
            the last 12 calendar months including the current one, oldest
            first, months without draws as 0) and `organization_states` (see
            `count_organization_states`).
        """
        cutoff = datetime.now(UTC) - RETENTION
        in_window = (UsageEvent.created_at >= cutoff, UsageEvent.org_id.in_(non_demo_org_ids()))

        events_by_type_rows = db.session.execute(
            select(UsageEvent.event_type, func.count())
            .where(*in_window)
            .group_by(UsageEvent.event_type)
        ).all()
        events_by_type: dict[str, int] = dict(
            cast("list[tuple[str, int]]", events_by_type_rows)
        )

        organization_states = count_organization_states(cutoff)
        return {
            "active_organizations": organization_states["active"],
            "events_by_type": events_by_type,
            "draws_per_month": _draws_per_month(datetime.now(UTC)),
            "organization_states": organization_states,
        }

    @staticmethod
    def purge_expired(app: Flask) -> None:
        """Hard-delete usage events past the retention window.

        Registered as a daily APScheduler job (see `register_background_jobs`),
        mirroring `org_retention.py`'s pattern.

        Args:
            app: The Flask application (needed for an app context — this
                runs outside any request).
        """
        with app.app_context():
            cutoff = datetime.now(UTC) - RETENTION
            db.session.execute(
                UsageEvent.__table__.delete().where(UsageEvent.created_at < cutoff)
            )
            db.session.commit()
            # The raw Core delete() above doesn't touch the session's identity
            # map, so an already-loaded UsageEvent instance would otherwise
            # still look alive to db.session.get() after this runs.
            db.session.expire_all()


def _draws_per_month(now: datetime) -> list[dict[str, Any]]:
    """Count non-demo `draw.started` events per calendar month.

    Args:
        now: The current UTC time; its month is the last of the 12.

    Returns:
        Twelve ``{"month": "YYYY-MM", "count": n}`` entries, oldest first.
    """
    first = now.year * 12 + now.month - 1 - 11
    month_starts = [datetime(m // 12, m % 12 + 1, 1, tzinfo=UTC) for m in range(first, first + 12)]
    month_bucket = func.date_trunc("month", UsageEvent.created_at)
    rows = db.session.execute(
        select(month_bucket, func.count())
        .where(
            UsageEvent.event_type == EVENT_DRAW_STARTED,
            UsageEvent.created_at >= month_starts[0],
            UsageEvent.org_id.in_(non_demo_org_ids()),
        )
        .group_by(month_bucket)
    ).all()
    counts = {bucket.strftime("%Y-%m"): count for bucket, count in rows}
    return [
        {"month": key, "count": counts.get(key, 0)}
        for key in (start.strftime("%Y-%m") for start in month_starts)
    ]
