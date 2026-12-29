"""Tests for OrgMetricsService: counts per organization and week, aggregates only."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from app import db
from app.features.membership.organization.domain.org_metrics_service import (
    LOGIN_WINDOW_DAYS,
    MIN_GROUP_SIZE,
    WEEK_COUNT,
    OrgMetricsService,
    login_class,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.usage_event_model import UsageEvent
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_CUSTOMER_CREATED,
    EVENT_DONATOR_CREATED,
    EVENT_DRAW_STARTED,
    EVENT_EXPORT_CREATED,
    EVENT_ITEM_CREATED,
    EVENT_LOGIN,
)

# A Wednesday; the 12-week window crosses the turn of the year.
NOW = datetime(2027, 1, 13, 12, 0, tzinfo=UTC)
THIS_MONDAY = datetime(2027, 1, 11, tzinfo=UTC)
FIRST_MONDAY = datetime(2026, 10, 26, tzinfo=UTC)


@pytest.fixture
def ctx(app):
    """Run the test inside an app context."""
    with app.app_context():
        yield


def _org(slug, **fields):
    """Persist a bare organization row; these figures never open an org schema."""
    organization = Organization(name=f"Verein {slug}", slug=slug, **fields)
    db.session.add(organization)
    db.session.commit()
    return organization


def _events(organization, event_type, created_at, count=1):
    """Persist ``count`` usage events at ``created_at``."""
    db.session.add_all(
        UsageEvent(event_type=event_type, org_id=organization.id, created_at=created_at)
        for _ in range(count)
    )
    db.session.commit()


def _metrics():
    return OrgMetricsService.get_organization_metrics(now=NOW)


def _only_row():
    rows = _metrics()["organizations"]
    assert len(rows) == 1
    return rows[0]


@pytest.mark.usefixtures("ctx")
class TestWeeks:
    """The weekly series."""

    def test_window_is_twelve_mondays_oldest_first(self):
        """Weeks are keyed by their Monday, so the turn of the year is unambiguous."""
        weeks = _metrics()["weeks"]

        assert len(weeks) == WEEK_COUNT == 12
        assert (weeks[0], weeks[-1]) == ("2026-10-26", "2027-01-11")
        assert "2026-12-28" in weeks

    def test_sunday_and_monday_fall_into_different_weeks(self):
        """The week changes on Monday 00:00 UTC."""
        org = _org("boundary")
        _events(org, EVENT_ITEM_CREATED, THIS_MONDAY - timedelta(seconds=1), count=2)
        _events(org, EVENT_ITEM_CREATED, THIS_MONDAY, count=3)

        series = _only_row()["metrics"][EVENT_ITEM_CREATED]

        assert series["weeks"][-2:] == [2, 3]
        assert series["total"] == 5

    def test_events_before_the_window_are_left_out(self):
        """The first week starts at its Monday; older events do not count."""
        org = _org("window")
        _events(org, EVENT_DRAW_STARTED, FIRST_MONDAY - timedelta(seconds=1))
        _events(org, EVENT_DRAW_STARTED, FIRST_MONDAY)

        series = _only_row()["metrics"][EVENT_DRAW_STARTED]

        assert series == {"total": 1, "weeks": [1] + [0] * 11}


@pytest.mark.usefixtures("ctx")
class TestOrganizations:
    """Which organizations appear, and with which data."""

    def test_an_organization_without_events_is_zero_filled(self):
        """A quiet organization is listed, not dropped."""
        org = _org("quiet")

        row = _only_row()

        assert (row["id"], row["name"]) == (str(org.id), "Verein quiet")
        assert row["last_action_week"] is None
        assert row["login_class"] == "0"
        assert set(row["metrics"]) == {
            EVENT_DRAW_STARTED,
            EVENT_ITEM_CREATED,
            EVENT_DONATOR_CREATED,
            EVENT_CUSTOMER_CREATED,
            EVENT_EXPORT_CREATED,
        }
        assert all(s == {"total": 0, "weeks": [0] * 12} for s in row["metrics"].values())

    def test_counts_stay_with_their_organization(self):
        """Rows are sorted by name and hold only their own events."""
        second, first = _org("b"), _org("a")
        _events(first, EVENT_ITEM_CREATED, NOW, count=2)
        _events(second, EVENT_ITEM_CREATED, NOW, count=7)

        rows = _metrics()["organizations"]

        assert [(r["name"], r["metrics"][EVENT_ITEM_CREATED]["total"]) for r in rows] == [
            ("Verein a", 2),
            ("Verein b", 7),
        ]

    def test_demo_and_deleted_organizations_are_left_out(self):
        """Only live, non-demo organizations are reported."""
        _org("demo", is_demo=True)
        _org("deleted", deleted_at=NOW)

        assert _metrics()["organizations"] == []


@pytest.mark.usefixtures("ctx")
class TestDisclosureRules:
    """Privacy rules applied before the figures leave the service."""

    def test_small_customer_counts_are_withheld(self):
        """1 to 4 new customers in a week become ``None``; 0 and 5 are shown."""
        org = _org("small")
        _events(org, EVENT_CUSTOMER_CREATED, THIS_MONDAY - timedelta(days=7), count=MIN_GROUP_SIZE - 1)
        _events(org, EVENT_CUSTOMER_CREATED, THIS_MONDAY, count=MIN_GROUP_SIZE)

        series = _only_row()["metrics"][EVENT_CUSTOMER_CREATED]

        assert series["weeks"][-3:] == [0, None, 5]
        assert series["total"] is None, "an exact total would reveal the withheld week"

    def test_exports_are_counted_exactly_and_are_an_action(self):
        """Exports are the organization's own actions, not a count of customers."""
        org = _org("exports")
        _events(org, EVENT_EXPORT_CREATED, THIS_MONDAY, count=1)

        row = _only_row()

        assert row["metrics"][EVENT_EXPORT_CREATED] == {"total": 1, "weeks": [0] * 11 + [1]}
        assert row["last_action_week"] == "2027-01-11"

    def test_customer_total_is_shown_when_no_week_is_withheld(self):
        """Without a withheld week the total reveals nothing new."""
        org = _org("large")
        _events(org, EVENT_CUSTOMER_CREATED, THIS_MONDAY, count=6)

        assert _only_row()["metrics"][EVENT_CUSTOMER_CREATED]["total"] == 6

    @pytest.mark.parametrize(
        ("count", "expected"),
        [(0, "0"), (1, "1-5"), (5, "1-5"), (6, "6-20"), (20, "6-20"), (21, ">20")],
    )
    def test_login_class_edges(self, count, expected):
        """Logins are reported as a class, never as a number."""
        assert login_class(count) == expected

    def test_logins_appear_only_as_a_class_of_the_login_window(self):
        """No weekly login series, no exact figure, and no login-based activity week."""
        org = _org("logins")
        _events(org, EVENT_LOGIN, NOW, count=17)
        _events(org, EVENT_LOGIN, NOW - timedelta(days=LOGIN_WINDOW_DAYS, seconds=1), count=9)

        row = _only_row()

        assert row["login_class"] == "6-20"
        assert row["last_action_week"] is None
        assert EVENT_LOGIN not in row["metrics"]
        assert "17" not in json.dumps({k: v for k, v in row.items() if k != "id"})

    def test_unregistered_event_types_are_not_reported(self):
        """A new event type needs its own output rule before it shows up."""
        org = _org("unknown")
        _events(org, "something.new", NOW, count=3)

        row = _only_row()

        assert "something.new" not in row["metrics"]
        assert row["last_action_week"] is None

    def test_last_action_is_reported_as_a_week(self):
        """The newest action is rounded to its Monday, also before the 12 weeks."""
        org = _org("last")
        _events(org, EVENT_ITEM_CREATED, datetime(2026, 8, 6, 9, 41, tzinfo=UTC))

        assert _only_row()["last_action_week"] == "2026-08-03"
