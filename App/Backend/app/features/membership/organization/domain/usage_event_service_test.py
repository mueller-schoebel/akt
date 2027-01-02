"""Tests for UsageEventService (AT-154)."""

import uuid
from datetime import UTC, datetime, timedelta

from app import db
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)
from app.features.membership.organization.domain.usage_event_model import UsageEvent
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_DRAW_STARTED,
    EVENT_ITEM_CREATED,
    UsageEventService,
)


def _make_org(app, suffix: str):
    """Create a real Organization + first admin for tests that need a real org_id FK target."""
    organization, _ = OrganizationService.create_organization(
        name=f"Usage Event Test Org {suffix}",
        slug=f"usage-event-test-{suffix}",
        admin_username=f"admin_{suffix}",
        admin_email=f"admin_{suffix}@test.example.com",
        admin_password="TestPass123!",
    )
    return organization


class TestLog:
    """Test cases for UsageEventService.log."""

    def test_records_an_event(self, app):
        """A logged event is persisted with the given type/org/year."""
        with app.app_context():
            org = _make_org(app, "log1")

            UsageEventService.log(EVENT_DRAW_STARTED, org.id, year=2026)

            event = db.session.query(UsageEvent).filter_by(org_id=org.id).one()
            assert event.event_type == EVENT_DRAW_STARTED
            assert event.year == 2026

    def test_never_raises_on_failure(self, app):
        """A logging failure (e.g. a bogus org_id violating the FK) is swallowed, not raised."""
        with app.app_context():
            UsageEventService.log(EVENT_ITEM_CREATED, uuid.uuid4())  # no such org


class TestGetPlatformUsageStats:
    """Test cases for UsageEventService.get_platform_usage_stats."""

    def test_counts_events_by_type(self, app):
        """events_by_type reflects real counts within the retention window."""
        with app.app_context():
            org = _make_org(app, "agg1")
            UsageEventService.log(EVENT_DRAW_STARTED, org.id, year=2026)
            UsageEventService.log(EVENT_ITEM_CREATED, org.id, year=2026)
            UsageEventService.log(EVENT_ITEM_CREATED, org.id, year=2026)

            stats = UsageEventService.get_platform_usage_stats()

            assert stats["events_by_type"][EVENT_DRAW_STARTED] >= 1
            assert stats["events_by_type"][EVENT_ITEM_CREATED] >= 2

    def test_counts_distinct_active_organizations(self, app):
        """active_organizations counts distinct orgs, not events."""
        with app.app_context():
            org = _make_org(app, "agg2")
            UsageEventService.log(EVENT_DRAW_STARTED, org.id, year=2026)
            UsageEventService.log(EVENT_ITEM_CREATED, org.id, year=2026)

            stats = UsageEventService.get_platform_usage_stats()

            assert stats["active_organizations"] >= 1

    def test_excludes_events_past_the_retention_window(self, app):
        """Events older than the 12-month retention window aren't counted."""
        with app.app_context():
            org = _make_org(app, "agg3")
            old_event = UsageEvent(
                event_type=EVENT_DRAW_STARTED,
                org_id=org.id,
                created_at=datetime.now(UTC) - timedelta(days=400),
            )
            db.session.add(old_event)
            db.session.commit()

            stats = UsageEventService.get_platform_usage_stats()

            # The old event's month shouldn't appear in draws_per_month.
            old_month = old_event.created_at.strftime("%Y-%m")
            assert old_month not in [row["month"] for row in stats["draws_per_month"]]


class TestPurgeExpired:
    """Test cases for UsageEventService.purge_expired."""

    def test_deletes_events_past_retention_leaves_recent_ones(self, app):
        """Only events older than the retention window are hard-deleted."""
        with app.app_context():
            org = _make_org(app, "purge1")
            old_event = UsageEvent(
                event_type=EVENT_DRAW_STARTED,
                org_id=org.id,
                created_at=datetime.now(UTC) - timedelta(days=400),
            )
            recent_event = UsageEvent(event_type=EVENT_ITEM_CREATED, org_id=org.id)
            db.session.add_all([old_event, recent_event])
            db.session.commit()
            old_id, recent_id = old_event.id, recent_event.id

            UsageEventService.purge_expired(app)

            # purge_expired opens its own nested app context/session; drop
            # this test's session so the assertions below re-query instead
            # of reading stale identity-map entries from before the delete.
            db.session.remove()

            assert db.session.get(UsageEvent, old_id) is None
            assert db.session.get(UsageEvent, recent_id) is not None
