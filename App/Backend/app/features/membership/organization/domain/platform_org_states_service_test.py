"""Tests for the Super-Admin organization state counts and demo separation (#1099).

Uses bare ``Organization`` rows (no org schema): every figure here reads only the
shared ``organizations`` and ``usage_events`` tables. The autouse cleanup empties
both tables before each test, so the counts are exact.
"""

from datetime import UTC, datetime, timedelta

from app import db
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.membership.organization.domain.platform_org_states_service import (
    count_organization_states,
)
from app.features.membership.organization.domain.usage_event_model import UsageEvent
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_DRAW_STARTED,
    EVENT_ITEM_CREATED,
    RETENTION,
    UsageEventService,
)


def _org(slug: str, *, is_demo: bool = False, deleted: bool = False) -> Organization:
    """Add one bare organization row and return it."""
    organization = Organization(
        name=slug,
        slug=slug,
        is_demo=is_demo,
        deleted_at=datetime.now(UTC) if deleted else None,
    )
    db.session.add(organization)
    db.session.commit()
    return organization


def _event(organization: Organization, event_type: str = EVENT_DRAW_STARTED, days_ago: int = 0):
    """Add one usage event for ``organization``, ``days_ago`` days in the past."""
    db.session.add(
        UsageEvent(
            event_type=event_type,
            org_id=organization.id,
            created_at=datetime.now(UTC) - timedelta(days=days_ago),
        )
    )
    db.session.commit()


def _cutoff() -> datetime:
    return datetime.now(UTC) - RETENTION


class TestCountOrganizationStates:
    """Test cases for count_organization_states."""

    def test_empty_platform_counts_zero(self, app):
        """With no organizations every state is 0."""
        with app.app_context():
            assert count_organization_states(_cutoff()) == {
                "created": 0,
                "active": 0,
                "soft_deleted": 0,
                "demo": 0,
            }

    def test_counts_each_state(self, app):
        """Created includes soft-deleted orgs; active needs a recent event and no soft-delete."""
        with app.app_context():
            used = _org("used")
            _org("unused")
            deleted = _org("deleted", deleted=True)
            stale = _org("stale")
            _event(used)
            _event(deleted)
            _event(stale, days_ago=400)

            assert count_organization_states(_cutoff()) == {
                "created": 4,
                "active": 1,
                "soft_deleted": 1,
                "demo": 0,
            }

    def test_demo_org_is_counted_only_as_demo(self, app):
        """A demo org with events adds to `demo` and to nothing else."""
        with app.app_context():
            demo = _org("demo", is_demo=True)
            _event(demo)

            assert count_organization_states(_cutoff()) == {
                "created": 0,
                "active": 0,
                "soft_deleted": 0,
                "demo": 1,
            }


class TestUsageStatsDemoSeparation:
    """Demo-org events stay out of the usage figures (F1)."""

    def test_demo_events_are_not_counted(self, app):
        """events_by_type, draws_per_month and active_organizations ignore demo events."""
        with app.app_context():
            real = _org("real")
            demo = _org("demo", is_demo=True)
            _event(real)
            _event(real, EVENT_ITEM_CREATED)
            _event(demo)
            _event(demo)
            _event(demo, EVENT_ITEM_CREATED)

            stats = UsageEventService.get_platform_usage_stats()

            assert stats["events_by_type"] == {EVENT_DRAW_STARTED: 1, EVENT_ITEM_CREATED: 1}
            assert stats["active_organizations"] == 1
            assert sum(month["count"] for month in stats["draws_per_month"]) == 1
            assert stats["organization_states"]["demo"] == 1

    def test_soft_deleted_org_events_still_count_but_org_is_not_active(self, app):
        """Events of a soft-deleted org stay in the totals; the org itself isn't active."""
        with app.app_context():
            deleted = _org("deleted", deleted=True)
            _event(deleted)

            stats = UsageEventService.get_platform_usage_stats()

            assert stats["events_by_type"] == {EVENT_DRAW_STARTED: 1}
            assert stats["active_organizations"] == 0
            assert stats["organization_states"]["soft_deleted"] == 1


class TestDrawsPerMonth:
    """draws_per_month always covers the last 12 calendar months."""

    def test_empty_platform_has_twelve_zero_months(self, app):
        """Without events the series still has 12 months ending with the current one."""
        with app.app_context():
            months = UsageEventService.get_platform_usage_stats()["draws_per_month"]

            assert len(months) == 12
            assert all(month["count"] == 0 for month in months)
            assert months[-1]["month"] == datetime.now(UTC).strftime("%Y-%m")
            assert months == sorted(months, key=lambda month: month["month"])

    def test_counts_land_in_their_month(self, app):
        """A draw today lands in the last entry; one older than 12 months is dropped."""
        with app.app_context():
            real = _org("real")
            _event(real)
            _event(real)
            _event(real, days_ago=400)

            months = UsageEventService.get_platform_usage_stats()["draws_per_month"]

            assert months[-1]["count"] == 2
            assert sum(month["count"] for month in months) == 2
