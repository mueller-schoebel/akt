"""Tests for GET /api/admin/metrics/organizations (Super Admin only)."""

import pytest

from app import db
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

URL = "/api/admin/metrics/organizations"


@pytest.fixture
def super_admin_auth_headers(app):
    """Auth headers of a freshly created SuperAdmin."""
    with app.app_context():
        super_admin = SuperAdmin(username="metricsroot", email="metricsroot@example.com")
        super_admin.set_password("RootPass123!")
        db.session.add(super_admin)
        db.session.commit()
        tokens = AuthService.generate_tokens(super_admin)
    return {"Authorization": f"Bearer {tokens['access_token']}"}


class TestOrganizationMetrics:
    """Access and response shape."""

    def test_super_admin_gets_aggregates_only(self, client, app, super_admin_auth_headers):
        """The response holds exactly the agreed keys, so no other field can slip in."""
        with app.app_context():
            db.session.add(Organization(name="Metrics Verein", slug="metrics-verein"))
            db.session.commit()

        response = client.get(URL, headers=super_admin_auth_headers)

        assert response.status_code == 200
        data = response.get_json()
        assert set(data) == {"weeks", "min_group_size", "login_window_days", "organizations"}
        row = next(o for o in data["organizations"] if o["name"] == "Metrics Verein")
        assert set(row) == {"id", "name", "last_action_week", "login_class", "metrics"}
        assert all(set(series) == {"total", "weeks"} for series in row["metrics"].values())

    def test_org_admin_gets_403(self, client, admin_auth_headers):
        """An organization's admin has no access to platform figures."""
        response = client.get(URL, headers=admin_auth_headers)

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_regular_user_gets_403(self, client, auth_headers):
        """A non-admin user has no access either."""
        assert client.get(URL, headers=auth_headers).status_code == 403

    def test_unauthenticated_gets_401(self, client):
        """Without a token the request is rejected."""
        assert client.get(URL).status_code == 401

    def test_is_read_only(self, client, super_admin_auth_headers):
        """The endpoint offers no write method."""
        assert client.post(URL, headers=super_admin_auth_headers, json={}).status_code == 405
