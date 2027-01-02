"""Tests for the org-admin self-service organization-settings routes (AT-200)."""

import pytest

from app import db
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


@pytest.fixture
def super_admin_auth_headers(app):
    """Build auth headers for a freshly created SuperAdmin JWT.

    Mirrors the inline fixture in ``organization/api/routes_test.py`` —
    fixtures aren't shared across test files here without a
    ``conftest.py`` entry, so it's copied rather than imported.
    """
    with app.app_context():
        super_admin = SuperAdmin(username="rootadmin", email="rootadmin@example.com")
        super_admin.set_password("RootPass123!")
        db.session.add(super_admin)
        db.session.commit()
        tokens = AuthService.generate_tokens(super_admin)

    return {
        "Authorization": f"Bearer {tokens['access_token']}",
        "Content-Type": "application/json",
    }


class TestUpdateOrganizationCurrency:
    """Test cases for PUT /api/organizations/me/currency."""

    def test_admin_can_set_a_valid_currency(self, client, admin_auth_headers, test_organization):
        """An org admin can set their own organization's currency."""
        response = client.put(
            "/api/organizations/me/currency",
            json={"currency": "USD"},
            headers=admin_auth_headers,
        )

        assert response.status_code == 200
        assert response.get_json() == {"currency": "USD"}

    def test_rejects_an_unknown_currency_code(self, client, admin_auth_headers, test_organization):
        """An unrecognized ISO 4217 code is rejected with the right error_code."""
        response = client.put(
            "/api/organizations/me/currency",
            json={"currency": "NOTREAL"},
            headers=admin_auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "organization.invalid_currency"

    def test_missing_currency_field_is_rejected(self, client, admin_auth_headers, test_organization):
        """A missing `currency` field is rejected before reaching the service."""
        response = client.put(
            "/api/organizations/me/currency",
            json={},
            headers=admin_auth_headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "organization.currency_field_invalid"

    def test_non_admin_user_is_forbidden(self, client, auth_headers):
        """A non-admin User is rejected by admin_required."""
        response = client.put(
            "/api/organizations/me/currency",
            json={"currency": "EUR"},
            headers=auth_headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.admin_required"

    def test_unauthenticated_request_is_rejected(self, client):
        """No JWT at all is rejected."""
        response = client.put("/api/organizations/me/currency", json={"currency": "EUR"})

        assert response.status_code == 401

    def test_super_admin_cannot_use_this_route(self, client, super_admin_auth_headers):
        """A SuperAdmin JWT (no organization_id claim) is rejected too."""
        response = client.put(
            "/api/organizations/me/currency",
            json={"currency": "EUR"},
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 403


class TestOrganizationRetention:
    """Test cases for GET/PUT /api/organizations/me/retention (AT-208)."""

    URL = "/api/organizations/me/retention"

    def test_get_returns_defaults_and_preview(self, client, admin_auth_headers, test_organization):
        """Without overrides the effective values are the platform defaults."""
        body = client.get(self.URL, headers=admin_auth_headers).get_json()

        assert body["customer_retention_months"] is None
        assert body["effective_customer_months"] == 36
        assert body["effective_donor_months"] == 72
        assert (body["min_months"], body["max_months"]) == (12, 120)
        assert body["affected_customers"] == 0

    def test_put_sets_and_resets_override(self, client, admin_auth_headers, test_organization):
        """An org admin can set values, 0 for unlimited, and null to reset."""
        response = client.put(
            self.URL,
            json={"customer_retention_months": 24, "donor_retention_months": 0},
            headers=admin_auth_headers,
        )
        body = response.get_json()
        assert response.status_code == 200
        assert (body["effective_customer_months"], body["effective_donor_months"]) == (24, 0)

        reset = client.put(
            self.URL,
            json={"customer_retention_months": None, "donor_retention_months": None},
            headers=admin_auth_headers,
        ).get_json()
        assert reset["effective_customer_months"] == 36

    @pytest.mark.parametrize(
        ("payload", "code"),
        [
            ({"customer_retention_months": 6, "donor_retention_months": 24}, "retention.customer_months_invalid"),
            ({"customer_retention_months": 24, "donor_retention_months": 999}, "retention.donor_months_invalid"),
            ({"customer_retention_months": "24", "donor_retention_months": 24}, "retention.customer_months_invalid"),
            ({"donor_retention_months": 24}, "retention.customer_months_invalid"),
        ],
    )
    def test_put_rejects_invalid_values(self, client, admin_auth_headers, test_organization, payload, code):
        """Out-of-range, wrongly typed or missing values return the field's error code."""
        response = client.put(self.URL, json=payload, headers=admin_auth_headers)

        assert response.status_code == 400
        assert response.get_json()["error_code"] == code

    def test_requires_admin(self, client, auth_headers, test_organization):
        """A non-admin user is rejected."""
        assert client.get(self.URL, headers=auth_headers).status_code == 403
        assert client.put(self.URL, json={}, headers=auth_headers).status_code == 403


class TestOrganizationRetentionPreview:
    """Test cases for GET /api/organizations/me/retention/preview."""

    URL = "/api/organizations/me/retention/preview"

    @pytest.mark.parametrize(
        ("customer", "donor", "periods"),
        [
            ("24", "default", [{"group": "customers", "old_months": 36, "new_months": 24}]),
            ("default", "default", []),
            ("0", "0", []),
            ("36", "60", [{"group": "donors", "old_months": 72, "new_months": 60}]),
        ],
    )
    def test_previews_new_values(
        self, client, admin_auth_headers, test_organization, customer, donor, periods
    ):
        """The answer tells whether a period gets shorter and how many people are due."""
        response = client.get(
            f"{self.URL}?customer_retention_months={customer}&donor_retention_months={donor}",
            headers=admin_auth_headers,
        )

        assert response.status_code == 200
        assert response.get_json() == {
            "shortened": bool(periods),
            "periods": periods,
            "affected_customers": 0,
            "affected_donors": 0,
            "additional_customers": 0,
            "additional_donors": 0,
            "spared_customers_open_prize": 0,
        }

    @pytest.mark.parametrize(
        ("query", "code"),
        [
            ("", "retention.customer_months_invalid"),
            ("?customer_retention_months=abc&donor_retention_months=24", "retention.customer_months_invalid"),
            ("?customer_retention_months=&donor_retention_months=24", "retention.customer_months_invalid"),
            ("?customer_retention_months=24&donor_retention_months=6", "retention.donor_months_invalid"),
            ("?customer_retention_months=default", "retention.donor_months_invalid"),
        ],
    )
    def test_rejects_invalid_values(self, client, admin_auth_headers, test_organization, query, code):
        """Missing, non-numeric or out-of-range values return the field's error code."""
        response = client.get(f"{self.URL}{query}", headers=admin_auth_headers)

        assert response.status_code == 400
        assert response.get_json()["error_code"] == code

    def test_requires_admin(self, client, auth_headers, test_organization):
        """A non-admin user is rejected."""
        assert client.get(self.URL, headers=auth_headers).status_code == 403


class TestRetentionDefaultsPreview:
    """Test cases for GET /api/admin/settings/retention-defaults/preview."""

    URL = "/api/admin/settings/retention-defaults/preview"

    def test_previews_new_defaults(self, client, super_admin_auth_headers, test_organization):
        """The answer contains counts only and the stored defaults stay."""
        response = client.get(
            f"{self.URL}?customer_retention_months=24&donor_retention_months=72",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        assert response.get_json() == {
            "shortened": True,
            "periods": [{"group": "customers", "old_months": 36, "new_months": 24}],
            "affected_organizations": 0,
            "affected_customers": 0,
            "affected_donors": 0,
            "additional_customers": 0,
            "additional_donors": 0,
            "spared_customers_open_prize": 0,
            "unchecked_organizations": 0,
        }
        stored = client.get(
            "/api/admin/settings/retention-defaults", headers=super_admin_auth_headers
        ).get_json()
        assert stored["customer_retention_months"] == 36

    @pytest.mark.parametrize(
        ("query", "code"),
        [
            ("?customer_retention_months=default&donor_retention_months=72", "retention.customer_months_invalid"),
            ("?customer_retention_months=24", "retention.donor_months_invalid"),
        ],
    )
    def test_rejects_invalid_values(self, client, super_admin_auth_headers, query, code):
        """Both values are required numbers; there is no default to fall back to."""
        response = client.get(f"{self.URL}{query}", headers=super_admin_auth_headers)

        assert response.status_code == 400
        assert response.get_json()["error_code"] == code

    def test_org_admin_forbidden(self, client, admin_auth_headers):
        """Org admins cannot preview platform defaults."""
        assert client.get(self.URL, headers=admin_auth_headers).status_code == 403


class TestRetentionDefaults:
    """Test cases for the super-admin /api/admin/settings/retention-defaults."""

    URL = "/api/admin/settings/retention-defaults"

    def test_super_admin_changes_platform_default(self, client, super_admin_auth_headers, admin_auth_headers):
        """The default changes and applies to orgs without an override."""
        put = client.put(
            self.URL,
            json={"customer_retention_months": 48, "donor_retention_months": 60},
            headers=super_admin_auth_headers,
        )
        assert put.status_code == 200
        assert client.get(self.URL, headers=super_admin_auth_headers).get_json() == {
            "customer_retention_months": 48,
            "donor_retention_months": 60,
        }
        org = client.get("/api/organizations/me/retention", headers=admin_auth_headers).get_json()
        assert org["effective_customer_months"] == 48

    def test_invalid_default_rejected(self, client, super_admin_auth_headers):
        """An out-of-range default returns the error code."""
        response = client.put(
            self.URL,
            json={"customer_retention_months": 5, "donor_retention_months": 60},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "retention.customer_months_invalid"

    def test_org_admin_forbidden(self, client, admin_auth_headers):
        """Org admins cannot change the platform default."""
        assert client.get(self.URL, headers=admin_auth_headers).status_code == 403
