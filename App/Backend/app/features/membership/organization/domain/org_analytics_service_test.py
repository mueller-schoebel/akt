"""Tests for OrgAnalyticsService.get_dashboard_stats."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.org_analytics_service import (
    OrgAnalyticsService,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item


@pytest.fixture
def org_session(app, test_organization):
    """An org-scoped session, closed on teardown even if the test's assertions fail.

    A bare `session.close()` at the end of a test body is skipped whenever
    an earlier `assert` in that same body raises — leaving the session
    open and blocking `test_organization`'s own schema-drop teardown
    (see `draw_assignment_service_test.py`'s identical fixture).
    """
    with app.app_context():
        session = get_org_session(test_organization["id"])
        yield session
        session.close()


def _seed_customer(session, portal_account_id=None):
    customer = Customer(
        first_name="Test",
        last_name="Customer",
        portal_account_id=portal_account_id,
    )
    session.add(customer)
    session.commit()
    return customer


def _seed_assignment(session, year, status="offen", delivery_method=None):
    """One assignment with a winner, in a draw of its own."""
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=year, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=year)
    session.add(draw_result)
    session.flush()
    assignment = DrawAssignment(
        draw_result_id=draw_result.id,
        item_id=item.id,
        draw_date=date(year, 12, 3),
        winning_number=1,
        status=status,
        delivery_method=delivery_method,
    )
    session.add(assignment)
    session.commit()
    return assignment


def _draw(session, year, rows, draw_at=None):
    """Persist one draw of ``year``; each row is a dict of ``DrawAssignment`` overrides.

    Defaults per row: drawn on Dec 3 of ``year``, one unit, status ``offen``,
    winner 1. Omitting ``delivery_method`` keeps the column default ``Versand``.
    """
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=99, donator_id=donator.id, year=year, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=year, draw_at=draw_at or datetime.now(UTC))
    session.add(draw_result)
    session.flush()
    for overrides in rows:
        fields = {
            "draw_date": date(year, 12, 3),
            "status": "offen",
            "quantity": 1,
            "winning_number": 1,
            **overrides,
        }
        session.add(DrawAssignment(draw_result_id=draw_result.id, item_id=item.id, **fields))
    session.commit()
    return draw_result


# Row override for `_draw`: an assignment with an open customer change request.
_PENDING = {"pending_change_request": {"delivery_method": "Abholung"}}


class TestGetDashboardStats:
    """Test cases for OrgAnalyticsService.get_dashboard_stats."""

    def test_registration_breakdown_counts_pwa_and_paper_customers(self, org_session):
        """PWA-linked and paper-only customers are counted separately."""
        _seed_customer(org_session, portal_account_id=uuid.uuid4())
        _seed_customer(org_session, portal_account_id=uuid.uuid4())
        _seed_customer(org_session, portal_account_id=None)

        stats = OrgAnalyticsService.get_dashboard_stats(org_session)

        assert stats["registration_breakdown"] == {"pwa": 2, "paper": 1}

    def test_fulfillment_and_delivery_method_breakdowns_reflect_real_data(self, org_session):
        """Unit counts are grouped correctly by status and delivery_method."""
        _draw(org_session, 2026, [
            {"status": "offen"},
            {"status": "verteilt", "delivery_method": "DHL"},
            {"status": "verteilt", "delivery_method": "DHL"},
            {"status": "problem"},
        ])

        stats = OrgAnalyticsService.get_dashboard_stats(org_session)

        assert stats["fulfillment_breakdown"] == {
            "offen": 1,
            "verteilt": 2,
            "problem": 1,
        }
        assert stats["delivery_method_breakdown"] == {
            "Versand": 2,
            "DHL": 2,
        }

    def test_year_filter_scopes_fulfillment_and_delivery_method_only(self, org_session):
        """A year filter excludes assignments drawn in other years, but never touches registration_breakdown."""
        _seed_customer(org_session, portal_account_id=uuid.uuid4())
        _seed_assignment(org_session, 2025, status="verteilt")
        _seed_assignment(org_session, 2026, status="offen")

        stats_2026 = OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)

        assert stats_2026["fulfillment_breakdown"] == {"offen": 1}
        # Registration breakdown is org-wide, unaffected by the year filter.
        assert stats_2026["registration_breakdown"] == {"pwa": 1, "paper": 0}

    def test_empty_org_returns_zero_counts(self, org_session):
        """A freshly provisioned org with no data returns all-zero/empty breakdowns."""
        stats = OrgAnalyticsService.get_dashboard_stats(org_session)

        assert stats["registration_breakdown"] == {"pwa": 0, "paper": 0}
        assert stats["fulfillment_breakdown"] == {}
        assert stats["delivery_method_breakdown"] == {}

    def test_pending_counts_ignore_resolved_requests(self, org_session):
        """Only unresolved requests count — a cleared (JSON null) one does not (HAP-44)."""
        # Both 2026 assignments share one draw: a second draw would supersede the first (#1108).
        newest_2026 = _draw(org_session, 2026, [_PENDING, _PENDING])
        _draw(org_session, 2025, [_PENDING])
        open_request, resolved = (
            org_session.query(DrawAssignment)
            .filter_by(draw_result_id=newest_2026.id)
            .order_by(DrawAssignment.id)
            .all()
        )
        resolved.pending_change_request = None
        customer = _seed_customer(org_session)
        customer.pending_contact_change = {"street": "Hauptstr. 1"}
        org_session.commit()

        stats = OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)

        assert open_request.pending_change_request == _PENDING["pending_change_request"]
        assert stats["pending_change_requests"] == 1
        assert stats["pending_contact_changes"] == 1


class TestLatestDrawFigures:
    """Fulfillment and delivery-method breakdowns read each year's newest draw, in units (#1102)."""

    def test_forced_redraw_counts_only_the_newest_draw_by_draw_at(self, org_session):
        """A later ``draw_at`` wins even when its draw has the lower id."""
        newest = datetime(2026, 12, 1, 12, tzinfo=UTC)
        _draw(org_session, 2026, [{"status": "verteilt", "quantity": 5}], draw_at=newest)
        _draw(
            org_session, 2026, [{"status": "problem", "quantity": 1}],
            draw_at=newest - timedelta(hours=1),
        )

        stats = OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)

        assert stats["fulfillment_breakdown"] == {"verteilt": 5}

    def test_forced_redraw_with_equal_draw_at_counts_only_the_higher_id(self, org_session):
        """With the same ``draw_at`` the higher ``DrawResult.id`` is the newest draw."""
        same_moment = datetime(2026, 12, 1, 12, tzinfo=UTC)
        _draw(org_session, 2026, [{"status": "offen", "quantity": 2}], draw_at=same_moment)
        _draw(org_session, 2026, [{"status": "verteilt", "quantity": 3}], draw_at=same_moment)

        stats = OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)

        assert stats["fulfillment_breakdown"] == {"verteilt": 3}

    def test_quantity_counts_units_not_assignment_rows(self, org_session):
        """An assignment of quantity 3 counts three units in its status and delivery method."""
        _draw(org_session, 2026, [
            {"status": "offen", "quantity": 3, "delivery_method": "Abholung"},
            {"status": "verteilt", "quantity": 2},
        ])

        stats = OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)

        assert stats["fulfillment_breakdown"] == {"offen": 3, "verteilt": 2}
        assert stats["delivery_method_breakdown"] == {"Abholung": 3, "Versand": 2}

    def test_assignments_without_winner_are_left_out_of_both_breakdowns(self, org_session):
        """No winner means nothing to hand out, so the row is in neither breakdown."""
        _draw(org_session, 2026, [
            {"status": "offen", "quantity": 4, "winning_number": None},
            {"status": "offen", "quantity": 2, "winning_number": 0},
            {"status": "verteilt", "quantity": 1},
        ])

        stats = OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)

        assert stats["fulfillment_breakdown"] == {"verteilt": 1}
        assert stats["delivery_method_breakdown"] == {"Versand": 1}

    def test_year_is_the_draw_result_year_and_each_year_uses_its_own_newest_draw(
        self, org_session
    ):
        """Assignments are scoped by DrawResult.year, not draw_date; no year sums each year's newest."""
        _draw(
            org_session, 2025, [{"status": "verteilt", "quantity": 2}],
            draw_at=datetime(2025, 12, 1, tzinfo=UTC),
        )
        _draw(
            org_session, 2025, [{"status": "offen", "quantity": 1}],
            draw_at=datetime(2025, 12, 2, tzinfo=UTC),
        )
        # Drawn for 2026, but the assignment's draw_date falls in 2025.
        _draw(org_session, 2026, [{"status": "verteilt", "quantity": 4, "draw_date": date(2025, 12, 3)}])

        assert OrgAnalyticsService.get_dashboard_stats(org_session, year=2025)[
            "fulfillment_breakdown"
        ] == {"offen": 1}
        assert OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)[
            "fulfillment_breakdown"
        ] == {"verteilt": 4}
        assert OrgAnalyticsService.get_dashboard_stats(org_session)[
            "fulfillment_breakdown"
        ] == {"offen": 1, "verteilt": 4}


class TestPendingChangeRequestsLatestDraw:
    """Open change requests count only on the assignments of each year's newest draw (#1108)."""

    def test_request_on_a_superseded_draw_is_not_counted(self, org_session):
        """A forced re-draw replaces the earlier draw: its requests drop out, the newest's count."""
        newest = datetime(2026, 12, 1, 12, tzinfo=UTC)
        _draw(org_session, 2026, [_PENDING, _PENDING], draw_at=newest - timedelta(hours=1))
        _draw(org_session, 2026, [_PENDING], draw_at=newest)

        stats = OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)

        assert stats["pending_change_requests"] == 1

    def test_later_draw_at_wins_even_with_the_lower_id(self, org_session):
        """The newest draw is chosen by ``draw_at``, so the lower-id draw can be the newest."""
        newest = datetime(2026, 12, 1, 12, tzinfo=UTC)
        _draw(org_session, 2026, [_PENDING], draw_at=newest)
        _draw(org_session, 2026, [_PENDING, _PENDING], draw_at=newest - timedelta(hours=1))

        stats = OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)

        assert stats["pending_change_requests"] == 1

    def test_equal_draw_at_counts_only_the_higher_id(self, org_session):
        """With the same ``draw_at`` the higher ``DrawResult.id`` is the newest draw."""
        same_moment = datetime(2026, 12, 1, 12, tzinfo=UTC)
        _draw(org_session, 2026, [_PENDING, _PENDING], draw_at=same_moment)
        _draw(org_session, 2026, [_PENDING], draw_at=same_moment)

        stats = OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)

        assert stats["pending_change_requests"] == 1

    def test_year_follows_the_draw_result_not_the_assignment_draw_date(self, org_session):
        """A 2026 draw's request with a 2025 ``draw_date`` belongs to 2026, not to 2025."""
        _draw(org_session, 2026, [{**_PENDING, "draw_date": date(2025, 12, 3)}])

        assert OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)[
            "pending_change_requests"
        ] == 1
        assert OrgAnalyticsService.get_dashboard_stats(org_session, year=2025)[
            "pending_change_requests"
        ] == 0

    def test_without_year_each_years_newest_draw_counts(self, org_session):
        """No year filter sums each year's newest draw; superseded draws of every year drop out."""
        _draw(org_session, 2025, [_PENDING, _PENDING], draw_at=datetime(2025, 12, 1, tzinfo=UTC))
        _draw(org_session, 2025, [_PENDING], draw_at=datetime(2025, 12, 2, tzinfo=UTC))
        _draw(
            org_session, 2026, [_PENDING, _PENDING, _PENDING],
            draw_at=datetime(2026, 12, 1, tzinfo=UTC),
        )
        _draw(org_session, 2026, [_PENDING], draw_at=datetime(2026, 12, 2, tzinfo=UTC))

        assert OrgAnalyticsService.get_dashboard_stats(org_session)[
            "pending_change_requests"
        ] == 2
        assert OrgAnalyticsService.get_dashboard_stats(org_session, year=2025)[
            "pending_change_requests"
        ] == 1
        assert OrgAnalyticsService.get_dashboard_stats(org_session, year=2026)[
            "pending_change_requests"
        ] == 1
