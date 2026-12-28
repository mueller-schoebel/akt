"""Tests for the public customer-portal smoke-test route."""

import json
from datetime import UTC, date, datetime, timedelta
from unittest.mock import patch

import pytest

from app.core.config.constants import DEMO_ROLE
from app.core.shared.db.org_engine import get_org_session
from app.features.customer_portal.domain.demo_calendar_clock_service import (
    DemoCalendarClockService,
)
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.demo_token import mint_demo_access_token
from app.features.membership.auth.domain.user_model import User
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin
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


def _december(day: int, year_offset: int = 0) -> str:
    """ISO date of a December day in the server's current year (plus an offset)."""
    return date(datetime.now(UTC).year + year_offset, 12, day).isoformat()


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

    def _demo_visitor_headers(self, app, organization_id) -> dict[str, str]:
        """Create a demo-role user in the organization and return its auth header."""
        from app import db as shared_db

        with app.app_context():
            user = User(
                username="clock-visitor",
                email="clock-visitor@example.com",
                role=DEMO_ROLE,
                organization_id=organization_id,
            )
            user.set_password("DemoPass123!")
            shared_db.session.add(user)
            shared_db.session.commit()
            token = mint_demo_access_token(user, timedelta(minutes=5))
        return {"Authorization": f"Bearer {token}"}

    @pytest.mark.parametrize("method", ["GET", "PUT"])
    def test_rejects_normal_user(self, client, test_user, auth_headers, method):
        """A user who is neither admin nor demo visitor can neither read nor set the clock."""
        response = client.open(
            "/api/admin/customer-portal/calendar-clock",
            method=method,
            json={"simulated_date": _december(10)},
            headers=auth_headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.admin_required"

    @pytest.mark.parametrize("method", ["GET", "PUT"])
    def test_rejects_admin_of_non_demo_org(self, client, admin_user, admin_auth_headers, method):
        """A regular (non-demo) org's admin can neither read nor set the override."""
        response = client.open(
            "/api/admin/customer-portal/calendar-clock",
            method=method,
            json={"simulated_date": _december(10)},
            headers=admin_auth_headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "calendar.demo_only"

    @pytest.mark.parametrize("method", ["GET", "PUT"])
    def test_rejects_demo_role_outside_a_demo_org(self, app, client, test_organization, method):
        """The demo role alone is not enough: its org must be the demo org, and nothing is stored."""
        headers = self._demo_visitor_headers(app, test_organization["id"])

        response = client.open(
            "/api/admin/customer-portal/calendar-clock",
            method=method,
            json={"simulated_date": _december(10)},
            headers=headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "calendar.demo_only"
        public = client.get(f"/api/public/customer-portal/calendar-clock/{test_organization['slug']}")
        assert public.get_json() == {"simulated_date": None}

    @pytest.mark.parametrize("method", ["GET", "PUT"])
    def test_rejects_super_admin(self, app, client, method):
        """A token without an organization gets 403, not a server error."""
        from app import db as shared_db

        with app.app_context():
            admin = SuperAdmin(username="clock-superadmin", email="clock-superadmin@example.com")
            admin.set_password("SuperSecure123!")
            shared_db.session.add(admin)
            shared_db.session.commit()
            token = AuthService.generate_tokens(admin)["access_token"]

        response = client.open(
            "/api/admin/customer-portal/calendar-clock",
            method=method,
            json={"simulated_date": _december(10)},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.admin_required"

    def test_demo_visitor_sets_reads_and_resets_the_clock(self, app, client, test_organization):
        """In the demo org the visitor sets the date, reads it back, sees it publicly and clears it."""
        self._mark_as_demo_org(test_organization["id"])
        headers = self._demo_visitor_headers(app, test_organization["id"])
        url = "/api/admin/customer-portal/calendar-clock"
        public_url = f"/api/public/customer-portal/calendar-clock/{test_organization['slug']}"

        assert client.get(url, headers=headers).get_json() == {"simulated_date": None}

        response = client.put(url, json={"simulated_date": _december(10)}, headers=headers)
        assert response.status_code == 200, response.get_json()
        assert response.get_json() == {"simulated_date": _december(10)}
        assert client.get(url, headers=headers).get_json() == {"simulated_date": _december(10)}
        assert client.get(public_url).get_json() == {"simulated_date": _december(10)}

        response = client.put(url, json={"simulated_date": None}, headers=headers)
        assert response.status_code == 200
        assert client.get(url, headers=headers).get_json() == {"simulated_date": None}

    @pytest.mark.parametrize("day", [1, 24, 31])
    def test_put_accepts_december_of_the_current_year(self, app, client, test_organization, day):
        """Every December day of the server's current year is valid."""
        self._mark_as_demo_org(test_organization["id"])
        headers = self._demo_visitor_headers(app, test_organization["id"])

        response = client.put(
            "/api/admin/customer-portal/calendar-clock", json={"simulated_date": _december(day)}, headers=headers
        )

        assert response.status_code == 200, response.get_json()
        assert response.get_json() == {"simulated_date": _december(day)}

    @pytest.mark.parametrize(
        "body",
        [
            pytest.param({"simulated_date": _december(10, year_offset=-1)}, id="previous-year"),
            pytest.param({"simulated_date": _december(10, year_offset=1)}, id="next-year"),
            pytest.param({"simulated_date": _december(1).replace("-12-", "-11-")}, id="november"),
            pytest.param({"simulated_date": _december(1).replace("-12-", "-01-")}, id="january"),
            pytest.param({"simulated_date": "not-a-date"}, id="unparsable"),
            pytest.param({"simulated_date": ""}, id="empty-string"),
            pytest.param({"simulated_date": 5}, id="number"),
            pytest.param({"simulated_date": False}, id="boolean"),
            pytest.param({"simulated_date": [_december(10)]}, id="list-value"),
            pytest.param({"simulated_date": {}}, id="object-value"),
            pytest.param({}, id="missing-key"),
            pytest.param([], id="empty-list-body"),
            pytest.param([_december(10)], id="list-body"),
            pytest.param("text", id="string-body"),
            pytest.param(7, id="number-body"),
            pytest.param(None, id="null-body"),
        ],
    )
    def test_put_rejects_invalid_body_and_keeps_the_stored_date(self, app, client, test_organization, body):
        """Anything but a December date of this year or an explicit null is a 400 and changes nothing."""
        self._mark_as_demo_org(test_organization["id"])
        headers = self._demo_visitor_headers(app, test_organization["id"])
        url = "/api/admin/customer-portal/calendar-clock"
        assert client.put(url, json={"simulated_date": _december(3)}, headers=headers).status_code == 200

        response = client.put(url, data=json.dumps(body), content_type="application/json", headers=headers)

        assert response.status_code == 400, response.get_json()
        assert response.get_json()["error_code"] == "calendar.invalid_simulated_date"
        assert client.get(url, headers=headers).get_json() == {"simulated_date": _december(3)}

    @pytest.mark.parametrize(
        ("data", "content_type"),
        [("{broken", "application/json"), ("", "application/json"), ("simulated_date=x", "text/plain")],
    )
    def test_put_rejects_a_body_that_is_not_json(self, app, client, test_organization, data, content_type):
        """Malformed, empty or non-JSON bodies get the same coded 400."""
        self._mark_as_demo_org(test_organization["id"])
        headers = self._demo_visitor_headers(app, test_organization["id"])

        response = client.put(
            "/api/admin/customer-portal/calendar-clock", data=data, content_type=content_type, headers=headers
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "calendar.invalid_simulated_date"

    def test_demo_org_admin_token_is_rejected(self, client, admin_user, admin_auth_headers):
        """An org-admin row inside the demo org is refused by the principal lookup (AT-152).

        Only the visitor principal (role ``demo``) may authenticate in a demo
        org, so it is the one that sets the override there.
        """
        self._mark_as_demo_org(admin_user["organization_id"])

        response = client.put(
            "/api/admin/customer-portal/calendar-clock",
            json={"simulated_date": _december(10)},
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
