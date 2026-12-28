"""Tests for the org-admin dashboard routes (stats, progress)."""

from datetime import UTC, date, datetime

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.org_test_utils import cleanup_org
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item


def _seed_data(organization_id, winning_number=None, pending_change_request=None):
    """One paper customer and one 2026 assignment, with ``winning_number`` as its winner.

    ``pending_change_request`` sets an open customer change request on that assignment.
    """
    session = get_org_session(organization_id)
    session.add(Customer(first_name="A", last_name="B", portal_account_id=None))
    session.commit()

    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Adventskranz", quantity=1, donator_id=donator.id, year=2026, unit_price=25)
    session.add(item)
    draw_result = DrawResult(year=2026)
    session.add(draw_result)
    session.flush()
    session.add(
        DrawAssignment(
            draw_result_id=draw_result.id,
            item_id=item.id,
            draw_date=date(2026, 12, 3),
            status="verteilt",
            winning_number=winning_number,
            pending_change_request=pending_change_request,
        )
    )
    session.commit()
    session.close()


class TestGetDashboardStats:
    """Test cases for GET /api/dashboard/stats."""

    def test_returns_breakdowns_for_an_admin(self, client, admin_auth_headers, test_organization):
        """An org admin gets the org's breakdowns back."""
        _seed_data(test_organization["id"], winning_number=7)

        response = client.get("/api/dashboard/stats", headers=admin_auth_headers)

        assert response.status_code == 200
        data = response.get_json()
        assert data["registration_breakdown"] == {"pwa": 0, "paper": 1}
        assert data["fulfillment_breakdown"] == {"verteilt": 1}
        assert data["delivery_method_breakdown"] == {"Versand": 1}

    def test_another_orgs_data_is_not_visible(
        self, client, admin_auth_headers, other_org_with_data
    ):
        """The other org's 2026 winner (latest draw) is not in the caller's breakdowns."""
        response = client.get("/api/dashboard/stats?year=2026", headers=admin_auth_headers)

        assert response.status_code == 200
        data = response.get_json()
        assert data["registration_breakdown"] == {"pwa": 0, "paper": 0}
        assert data["fulfillment_breakdown"] == {}
        assert data["delivery_method_breakdown"] == {}

    def test_another_orgs_pending_requests_are_not_counted(
        self, client, admin_auth_headers, test_organization, other_org_with_pending_request
    ):
        """Only the caller's own open request counts; the other org's newest-draw request does not."""
        _seed_data(
            test_organization["id"],
            winning_number=7,
            pending_change_request={"delivery_method": "Abholung"},
        )

        response = client.get("/api/dashboard/stats?year=2026", headers=admin_auth_headers)

        assert response.status_code == 200
        assert response.get_json()["pending_change_requests"] == 1

    def test_year_query_param_scopes_the_breakdowns(
        self, client, admin_auth_headers, test_organization
    ):
        """?year=<Y> filters the fulfillment/delivery-method breakdowns to that year."""
        _seed_data(test_organization["id"])

        response = client.get(
            "/api/dashboard/stats?year=2025", headers=admin_auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["fulfillment_breakdown"] == {}

    def test_non_admin_user_is_forbidden(self, client, auth_headers):
        """A non-admin User is rejected by admin_required."""
        response = client.get("/api/dashboard/stats", headers=auth_headers)

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.admin_required"

    def test_unauthenticated_request_is_rejected(self, client):
        """No JWT at all is rejected."""
        response = client.get("/api/dashboard/stats")

        assert response.status_code == 401


@pytest.fixture
def other_org_with_data(app):
    """A second org with its own admin and the seeded 2026 prize and draw (with a winner)."""
    with app.app_context():
        organization, _admin = OrganizationService.create_organization(
            name="Other Verein e.V.",
            slug="other-progress-org",
            admin_username="otherprogressadmin",
            admin_email="otherprogressadmin@example.com",
            admin_password="OtherPass123!",
        )
        _seed_data(organization.id, winning_number=7)
        yield organization
        cleanup_org(organization)


@pytest.fixture
def other_org_with_pending_request(app):
    """A second org whose newest 2026 draw has an open change request (#1108)."""
    with app.app_context():
        organization, _admin = OrganizationService.create_organization(
            name="Pending Verein e.V.",
            slug="other-pending-org",
            admin_username="otherpendingadmin",
            admin_email="otherpendingadmin@example.com",
            admin_password="OtherPass123!",
        )
        _seed_data(
            organization.id,
            winning_number=7,
            pending_change_request={"delivery_method": "Abholung"},
        )
        yield organization
        cleanup_org(organization)


class TestGetDashboardProgress:
    """Test cases for GET /api/dashboard/progress (#1097)."""

    def test_returns_the_year_kpis_for_an_admin(
        self, client, admin_auth_headers, test_organization
    ):
        """An org admin gets the year's aggregate KPIs."""
        _seed_data(test_organization["id"])

        response = client.get("/api/dashboard/progress?year=2026", headers=admin_auth_headers)

        assert response.status_code == 200
        data = response.get_json()
        assert (data["year"], data["item_count"], data["unit_count"]) == (2026, 1, 1)
        assert data["total_value"] == 25.0
        assert data["has_draw"] is True
        assert data["drawn_units"] == 0  # the seeded assignment has no winner
        assert data["unassigned_units"] == 1
        assert data["delivery_rate"] is None

    def test_another_orgs_data_is_not_visible(
        self, client, admin_auth_headers, other_org_with_data
    ):
        """Figures come from the caller's own org schema only."""
        response = client.get("/api/dashboard/progress?year=2026", headers=admin_auth_headers)

        assert response.status_code == 200
        data = response.get_json()
        assert (data["item_count"], data["has_draw"]) == (0, False)

    def test_defaults_to_the_current_year(self, client, admin_auth_headers):
        """Without ?year= the current calendar year is used."""
        response = client.get("/api/dashboard/progress", headers=admin_auth_headers)

        assert response.status_code == 200
        assert response.get_json()["year"] == datetime.now(UTC).year

    @pytest.mark.parametrize("year", ["abc", "2019", "2101", ""])
    def test_invalid_year_is_rejected(self, client, admin_auth_headers, year):
        """A non-integer or out-of-range year is a 400 with a stable error_code."""
        response = client.get(
            f"/api/dashboard/progress?year={year}", headers=admin_auth_headers
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "dashboard.invalid_year"

    def test_non_admin_user_is_forbidden(self, client, auth_headers):
        """A non-admin User is rejected by admin_required."""
        response = client.get("/api/dashboard/progress", headers=auth_headers)

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.admin_required"

    def test_unauthenticated_request_is_rejected(self, client):
        """No JWT at all is rejected."""
        response = client.get("/api/dashboard/progress")

        assert response.status_code == 401


def _seed_delivery(organization_id):
    """One 2026 draw: 3 units on day 5 with a winner (offen), 1 unit without a winner."""
    session = get_org_session(organization_id)
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item = Item(name="Stollen", quantity=4, donator_id=donator.id, year=2026, unit_price=8)
    session.add(item)
    draw_result = DrawResult(year=2026)
    session.add(draw_result)
    session.flush()
    for quantity, winning_number in ((3, 17), (1, None)):
        session.add(
            DrawAssignment(
                draw_result_id=draw_result.id, item_id=item.id, draw_date=date(2026, 12, 5),
                quantity=quantity, winning_number=winning_number, status="offen",
            )
        )
    session.commit()
    session.close()


@pytest.fixture
def other_org_with_delivery(app):
    """A second org with its own 2026 draw (units with a winner)."""
    with app.app_context():
        organization, _admin = OrganizationService.create_organization(
            name="Other Delivery e.V.",
            slug="other-delivery-org",
            admin_username="otherdeliveryadmin",
            admin_email="otherdeliveryadmin@example.com",
            admin_password="OtherPass123!",
        )
        _seed_delivery(organization.id)
        yield organization
        cleanup_org(organization)


class TestGetDashboardDeliveryByDay:
    """Test cases for GET /api/dashboard/delivery-by-day (#1098)."""

    def test_returns_units_per_day_and_status_for_an_admin(
        self, client, admin_auth_headers, test_organization
    ):
        """24 days; units with a winner by status; units without a winner as one total."""
        _seed_delivery(test_organization["id"])

        response = client.get(
            "/api/dashboard/delivery-by-day?year=2026", headers=admin_auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert (data["year"], data["has_draw"], data["unassigned_units"]) == (2026, True, 1)
        assert [day["day"] for day in data["days"]] == list(range(1, 25))
        assert data["days"][4] == {"day": 5, "offen": 3, "verteilt": 0, "problem": 0}

    def test_another_orgs_data_is_not_visible(
        self, client, admin_auth_headers, other_org_with_delivery
    ):
        """Figures come from the caller's own org schema only."""
        response = client.get(
            "/api/dashboard/delivery-by-day?year=2026", headers=admin_auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert (data["has_draw"], data["unassigned_units"]) == (False, 0)
        assert all(day["offen"] == 0 for day in data["days"])

    def test_defaults_to_the_current_year(self, client, admin_auth_headers):
        """Without ?year= the current calendar year is used."""
        response = client.get("/api/dashboard/delivery-by-day", headers=admin_auth_headers)

        assert response.status_code == 200
        assert response.get_json()["year"] == datetime.now(UTC).year

    @pytest.mark.parametrize("year", ["abc", "2019", "2101", ""])
    def test_invalid_year_is_rejected(self, client, admin_auth_headers, year):
        """A non-integer or out-of-range year is a 400 with a stable error_code."""
        response = client.get(
            f"/api/dashboard/delivery-by-day?year={year}", headers=admin_auth_headers
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "dashboard.invalid_year"

    def test_non_admin_user_is_forbidden(self, client, auth_headers):
        """A non-admin User is rejected by admin_required."""
        response = client.get("/api/dashboard/delivery-by-day", headers=auth_headers)

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.admin_required"

    def test_unauthenticated_request_is_rejected(self, client):
        """No JWT at all is rejected."""
        response = client.get("/api/dashboard/delivery-by-day")

        assert response.status_code == 401


def _add_draw(session, item, draw_at, rows):
    """Persist one draw of ``item.year``; ``rows`` = (day, status, quantity, winner, method)."""
    draw_result = DrawResult(year=item.year, draw_at=draw_at)
    session.add(draw_result)
    session.flush()
    for day, status, quantity, winning_number, delivery_method in rows:
        session.add(
            DrawAssignment(
                draw_result_id=draw_result.id, item_id=item.id,
                draw_date=date(item.year, 12, day), status=status, quantity=quantity,
                winning_number=winning_number, delivery_method=delivery_method,
            )
        )
    session.commit()


def _seed_figures(organization_id):
    """2026: a superseded draw, then a forced re-draw; plus one draw of 2025.

    The re-draw (units with a winner) is day 5 offen 3 (Versand), day 9 verteilt 2
    (Abholung) and 1 (Versand), day 24 problem 1 (Versand). It also holds day 12 offen 2
    without a winner. The superseded draw (offen 9, verteilt 2) and the 2025 draw
    (verteilt 4) must not show up for 2026.
    """
    session = get_org_session(organization_id)
    donator = Donator(name="Bäckerei Müller")
    session.add(donator)
    session.flush()
    item_2025 = Item(name="Lebkuchen", quantity=4, donator_id=donator.id, year=2025, unit_price=3)
    item_2026 = Item(name="Stollen", quantity=99, donator_id=donator.id, year=2026, unit_price=8)
    session.add_all([item_2025, item_2026])
    session.flush()

    _add_draw(session, item_2026, datetime(2026, 11, 1, tzinfo=UTC), [
        (5, "offen", 9, 40, "Versand"),
        (5, "verteilt", 2, 41, "Versand"),
    ])
    _add_draw(session, item_2025, datetime(2025, 12, 1, tzinfo=UTC), [
        (3, "verteilt", 4, 50, "Versand"),
    ])
    _add_draw(session, item_2026, datetime(2026, 11, 2, tzinfo=UTC), [
        (5, "offen", 3, 17, "Versand"),
        (9, "verteilt", 2, 18, "Abholung"),
        (9, "verteilt", 1, 19, "Versand"),
        (12, "offen", 2, None, "Versand"),
        (24, "problem", 1, 20, "Versand"),
    ])
    session.close()


class TestDashboardFiguresAgree:
    """/stats, /progress and /delivery-by-day report the same figures for one year (#1102)."""

    def test_the_endpoints_agree_on_the_same_year(
        self, client, admin_auth_headers, test_organization
    ):
        """Literal figures of the newest draw, cross-checked against each other."""
        _seed_figures(test_organization["id"])

        responses = {
            path: client.get(path, headers=admin_auth_headers)
            for path in (
                "/api/dashboard/stats?year=2026",
                "/api/dashboard/progress?year=2026",
                "/api/dashboard/delivery-by-day?year=2026",
            )
        }
        assert {response.status_code for response in responses.values()} == {200}
        stats, progress, delivery = (r.get_json() for r in responses.values())

        # Literal expectations: 3 + 3 + 1 units with a winner; 2 units without one.
        assert stats["fulfillment_breakdown"] == {"offen": 3, "verteilt": 3, "problem": 1}
        assert stats["delivery_method_breakdown"] == {"Versand": 5, "Abholung": 2}
        assert (progress["drawn_units"], progress["delivered_units"]) == (7, 3)
        assert (progress["unassigned_units"], delivery["unassigned_units"]) == (2, 2)
        assert progress["delivery_rate"] == pytest.approx(3 / 7)
        non_empty_days = {
            day["day"]: {s: day[s] for s in ("offen", "verteilt", "problem")}
            for day in delivery["days"]
            if any(day[s] for s in ("offen", "verteilt", "problem"))
        }
        assert non_empty_days == {
            5: {"offen": 3, "verteilt": 0, "problem": 0},
            9: {"offen": 0, "verteilt": 3, "problem": 0},
            24: {"offen": 0, "verteilt": 0, "problem": 1},
        }

        # The same figures, computed three ways.
        assert sum(stats["fulfillment_breakdown"].values()) == progress["drawn_units"]
        assert sum(stats["delivery_method_breakdown"].values()) == progress["drawn_units"]
        assert stats["fulfillment_breakdown"].get("verteilt", 0) == progress["delivered_units"]
        for status in ("offen", "verteilt", "problem"):
            assert stats["fulfillment_breakdown"].get(status, 0) == sum(
                day[status] for day in delivery["days"]
            )

    def test_all_years_sum_each_years_newest_draw(
        self, client, admin_auth_headers, test_organization
    ):
        """Without ?year= every year counts through its own newest draw (2025 adds 4 units)."""
        _seed_figures(test_organization["id"])

        response = client.get("/api/dashboard/stats", headers=admin_auth_headers)

        assert response.status_code == 200
        assert response.get_json()["fulfillment_breakdown"] == {
            "offen": 3, "verteilt": 7, "problem": 1,
        }
