"""Tests for the public customer-portal smoke-test route."""

from datetime import UTC, date, datetime
from unittest.mock import patch

from app.core.shared.db.org_engine import get_org_session
from app.features.customer_portal.domain.demo_calendar_clock_service import (
    DemoCalendarClockService,
)
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


class TestCustomerPortalStatus:
    """Test cases for the unauthenticated status endpoint."""

    def test_status_ok_without_auth(self, client):
        """The status route must be reachable without any Authorization header."""
        response = client.get("/api/public/customer-portal/status")

        assert response.status_code == 200
        data = response.get_json()
        assert data == {"status": "ok"}


class TestPublicCalendarRoute:
    """Test cases for GET /api/public/customer-portal/calendar/<org_slug>.

    The route always resolves the real current year server-side (HAP-20) —
    it no longer accepts a year from the caller — so these tests seed data
    for `datetime.now(UTC).year` and mock `CalendarClock` (as the service
    tests do) to control which doors are open/locked deterministically.
    """

    def _seed(self, org_id, year):
        session = get_org_session(org_id)
        session.add(YearMetadata(year=year, highest_ticket_number=999))
        session.flush()

        donator = Donator(name="Bäckerei Müller")
        session.add(donator)
        session.flush()

        item = Item(
            name="Adventskranz",
            quantity=1,
            donator_id=donator.id,
            year=year,
            unit_price=25,
        )
        session.add(item)
        session.flush()

        item_2 = Item(
            name="Gutschein",
            quantity=1,
            donator_id=donator.id,
            year=year,
            unit_price=10,
        )
        session.add(item_2)
        session.flush()

        draw_result = DrawResult(year=year)
        session.add(draw_result)
        session.flush()

        session.add(
            DrawAssignment(
                draw_result_id=draw_result.id,
                item_id=item.id,
                draw_date=date(year, 12, 1),
                winning_number=7,
            )
        )
        session.add(
            DrawAssignment(
                draw_result_id=draw_result.id,
                item_id=item_2.id,
                draw_date=date(year, 12, 1),
                winning_number=8,
            )
        )
        session.commit()
        session.close()

    def test_returns_24_doors_without_auth(self, client, test_organization):
        """The route is reachable with no Authorization header and returns 24 doors."""
        year = datetime.now(UTC).year
        self._seed(test_organization["id"], year)

        response = client.get(
            f"/api/public/customer-portal/calendar/{test_organization['slug']}"
        )

        assert response.status_code == 200
        data = response.get_json()
        assert len(data) == 24
        assert all("customer" not in key for door in data for key in door)

    @patch("app.features.customer_portal.domain.public_calendar_service.CalendarClock")
    def test_locked_door_returns_empty_prizes_list(
        self, mock_clock, client, test_organization
    ):
        """A locked door's HTTP response has prizes: [], not null."""
        year = datetime.now(UTC).year
        self._seed(test_organization["id"], year)
        mock_clock.get_open_door_count.return_value = 0

        response = client.get(
            f"/api/public/customer-portal/calendar/{test_organization['slug']}"
        )

        assert response.status_code == 200
        data = response.get_json()
        locked_door = next(door for door in data if door["locked"])
        assert locked_door["prizes"] == []

    @patch("app.features.customer_portal.domain.public_calendar_service.CalendarClock")
    def test_day_with_multiple_assignments_returns_all_prizes(
        self, mock_clock, client, test_organization
    ):
        """A day with two assignments surfaces both prizes in the response."""
        year = datetime.now(UTC).year
        self._seed(test_organization["id"], year)
        mock_clock.get_open_door_count.return_value = 24

        response = client.get(
            f"/api/public/customer-portal/calendar/{test_organization['slug']}"
        )

        assert response.status_code == 200
        data = response.get_json()
        day_1 = next(door for door in data if door["day"] == 1)
        assert not day_1["locked"]
        assert len(day_1["prizes"]) == 2
        winning_numbers = {p["winning_number"] for p in day_1["prizes"]}
        assert winning_numbers == {7, 8}

    def test_unknown_org_slug_returns_404_with_error_code(self, client):
        """An unknown org slug returns 404 with the organization.not_found code."""
        response = client.get(
            "/api/public/customer-portal/calendar/does-not-exist"
        )

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "organization.not_found"

    def test_no_year_metadata_returns_404_with_error_code(
        self, client, test_organization
    ):
        """No YearMetadata for the current year returns calendar.year_not_found."""
        response = client.get(
            f"/api/public/customer-portal/calendar/{test_organization['slug']}"
        )

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "calendar.year_not_found"


class TestPublicOrganizationRoute:
    """Test cases for GET /api/public/customer-portal/organization/<org_slug>."""

    def test_returns_name_and_slug_without_auth(self, client, test_organization):
        """The route is reachable without any Authorization header."""
        response = client.get(
            f"/api/public/customer-portal/organization/{test_organization['slug']}"
        )

        assert response.status_code == 200
        assert response.get_json() == {
            "name": test_organization["name"],
            "slug": test_organization["slug"],
        }

    def test_unknown_org_slug_returns_404_with_error_code(self, client):
        """An unknown org slug returns 404 with the organization.not_found code."""
        response = client.get(
            "/api/public/customer-portal/organization/does-not-exist"
        )

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "organization.not_found"


class TestPublicCalendarClockRoute:
    """Test cases for GET /api/public/customer-portal/calendar-clock/<org_slug>."""

    def test_returns_null_with_no_override_set(self, client, test_organization):
        """A fresh org with no override reports simulated_date: null."""
        response = client.get(
            f"/api/public/customer-portal/calendar-clock/{test_organization['slug']}"
        )

        assert response.status_code == 200
        assert response.get_json() == {"simulated_date": None}

    def test_unknown_org_slug_returns_404_with_error_code(self, client):
        """An unknown org slug returns 404 with the organization.not_found code."""
        response = client.get(
            "/api/public/customer-portal/calendar-clock/does-not-exist"
        )

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "organization.not_found"


class TestAdminCalendarClockRoute:
    """Test cases for GET/PUT /api/admin/customer-portal/calendar-clock."""

    def _mark_as_demo_org(self, organization_id) -> None:
        """Flip the calling admin's org to is_demo=True (required for PUT to succeed)."""
        from app import db as shared_db

        organization = Organization.query.filter_by(id=organization_id).first()
        organization.is_demo = True
        shared_db.session.commit()

    def test_get_requires_auth(self, client):
        """The admin GET route rejects requests with no JWT."""
        response = client.get("/api/admin/customer-portal/calendar-clock")

        assert response.status_code == 401

    def test_put_requires_admin_role(self, client, test_user, auth_headers):
        """A non-admin user's JWT is rejected."""
        response = client.put(
            "/api/admin/customer-portal/calendar-clock",
            json={"simulated_date": "2026-12-10"},
            headers=auth_headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.admin_required"

    def test_put_rejects_non_demo_org(self, client, admin_user, admin_auth_headers):
        """A regular (non-demo) org's admin cannot set the override."""
        response = client.put(
            "/api/admin/customer-portal/calendar-clock",
            json={"simulated_date": "2026-12-10"},
            headers=admin_auth_headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "calendar.demo_only"

    def test_demo_org_admin_token_is_rejected(self, client, admin_user, admin_auth_headers):
        """An org-admin row inside the demo org is refused by the principal lookup (AT-152).

        Since the demo visitor has role ``demo`` (not admin) and any other user
        of a demo org is rejected, nobody can set the override over HTTP at the
        moment; see the PR notes. The override wiring is covered below through
        ``DemoCalendarClockService``.
        """
        self._mark_as_demo_org(admin_user["organization_id"])

        response = client.put(
            "/api/admin/customer-portal/calendar-clock",
            json={"simulated_date": "2026-12-10"},
            headers=admin_auth_headers,
        )

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.user_not_found_or_inactive"

    def test_override_changes_what_the_public_calendar_shows(
        self, client, admin_user, test_organization
    ):
        """A stored override actually changes what the public GET calendar returns.

        Integration-style: proves the wiring end-to-end, not just that each
        endpoint works in isolation.
        """
        self._mark_as_demo_org(admin_user["organization_id"])

        org_id = test_organization["id"]
        year = datetime.now(UTC).year
        session = get_org_session(org_id)
        session.add(YearMetadata(year=year, highest_ticket_number=999))
        session.flush()
        donator = Donator(name="Bäckerei Müller")
        session.add(donator)
        session.flush()
        item = Item(
            name="Adventskranz", quantity=1, donator_id=donator.id, year=year, unit_price=25
        )
        session.add(item)
        session.flush()
        draw_result = DrawResult(year=year)
        session.add(draw_result)
        session.flush()
        session.add(
            DrawAssignment(
                draw_result_id=draw_result.id,
                item_id=item.id,
                draw_date=date(year, 12, 5),
                winning_number=7,
            )
        )
        DemoCalendarClockService.set_simulated_date(session, date(year, 12, 5))
        session.commit()
        session.close()

        response = client.get(
            f"/api/public/customer-portal/calendar/{test_organization['slug']}"
        )

        doors = response.get_json()
        assert doors[4]["locked"] is False  # day 5
        assert doors[5]["locked"] is True  # day 6


class TestPublicDeliveryMethodsRoute:
    """Test cases for GET .../delivery-methods/<org_slug>/<year>."""

    def test_returns_delivery_methods_without_auth(self, client, test_organization):
        """The endpoint is reachable without any Authorization header."""
        from app.features.tombola.year.domain.delivery_method_model import (
            DeliveryMethod,
        )

        session = get_org_session(test_organization["id"])
        session.add(DeliveryMethod(year=2026, name="Versand", is_default=True))
        session.commit()
        session.close()

        response = client.get(
            f"/api/public/customer-portal/delivery-methods/{test_organization['slug']}/2026"
        )

        assert response.status_code == 200
        assert response.get_json()[0]["name"] == "Versand"


class TestVapidPublicKeyRoute:
    """Test cases for GET /api/public/customer-portal/vapid-public-key."""

    def test_returns_the_configured_public_key(self, client, app):
        """The endpoint is reachable without auth and returns a non-empty configured key."""
        response = client.get("/api/public/customer-portal/vapid-public-key")

        assert response.status_code == 200
        data = response.get_json()
        assert data["public_key"] == app.config["VAPID_PUBLIC_KEY"]
        assert data["public_key"]

    def test_returns_400_when_no_key_is_configured(self, client, app):
        """An empty VAPID_PUBLIC_KEY (misconfigured deployment) returns a clear error."""
        original = app.config["VAPID_PUBLIC_KEY"]
        app.config["VAPID_PUBLIC_KEY"] = ""
        try:
            response = client.get("/api/public/customer-portal/vapid-public-key")
        finally:
            app.config["VAPID_PUBLIC_KEY"] = original

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "push.not_configured"
