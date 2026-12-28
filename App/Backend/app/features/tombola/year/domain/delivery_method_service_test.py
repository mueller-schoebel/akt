"""
Tests for delivery method service business logic.

Tests cover:
- Retrieving delivery methods for a year
- Creating custom delivery methods
- Deleting custom delivery methods
- Error handling and edge cases

These exercise DeliveryMethodService only through the real API (client +
auth_headers), never by calling the service class directly. The service
resolves its session via get_current_org_session(), which requires a real
request context carrying the JWT's organization_id claim (set up by the
before_request hook in app/core/shared/db/org_context.py) — a bare
app.app_context() has no such request, so direct service calls would raise
PermissionError("auth.organization_required") outside of a request.
"""

import pytest

# Grant test_user the 'draws' permission for every test in this module (AT-165).
#
# This file exercises DeliveryMethodService entirely through the real API
# (see module docstring) using auth_headers, which now requires the
# 'draws' feature permission.
pytestmark = pytest.mark.grant_permissions("draws")


TEST_YEAR = 2024


class TestDeliveryMethodService:
    """Test cases for DeliveryMethodService business logic."""

    def test_get_all_for_year_success(self, client, auth_headers):
        """Test retrieving all delivery methods including defaults.

        No prior setup needed (AT-142): a year's delivery methods (and
        their defaults) are created on first access, not gated behind a
        separately-created "year context".
        """
        response = client.get(
            f"/api/delivery-methods/{TEST_YEAR}", headers=auth_headers
        )
        assert response.status_code == 200
        methods = response.get_json()
        assert len(methods) == 2
        names = [m["name"] for m in methods]
        assert "Versand" in names
        assert "Abholung" in names
        assert all(m["is_default"] for m in methods)

    def test_get_all_for_year_creates_defaults_for_any_year(self, client, auth_headers):
        """Test that a never-before-seen year still returns default methods (AT-142)."""
        response = client.get("/api/delivery-methods/9999", headers=auth_headers)
        assert response.status_code == 200
        methods = response.get_json()
        assert len(methods) == 2

    def test_create_custom_method_success(self, client, auth_headers):
        """Test successful custom method creation."""
        response = client.post(
            f"/api/delivery-methods/{TEST_YEAR}/custom",
            json={"name": "  DHL Express  "},
            headers=auth_headers,
        )
        assert response.status_code == 201
        method = response.get_json()
        assert method["id"] is not None
        assert method["name"] == "DHL Express"
        assert method["is_default"] is False

        # Verify it shows up in list
        list_response = client.get(
            f"/api/delivery-methods/{TEST_YEAR}", headers=auth_headers
        )
        methods = list_response.get_json()
        assert len(methods) == 3
        assert any(m["name"] == "DHL Express" for m in methods)

    def test_create_custom_method_empty_name(self, client, auth_headers):
        """Test creating custom method with empty name returns 400."""
        response = client.post(
            f"/api/delivery-methods/{TEST_YEAR}/custom",
            json={"name": "   "},
            headers=auth_headers,
        )
        assert response.status_code == 400

    def test_create_custom_method_too_long(self, client, auth_headers):
        """Test creating custom method with name exceeding 100 characters."""
        response = client.post(
            f"/api/delivery-methods/{TEST_YEAR}/custom",
            json={"name": "a" * 101},
            headers=auth_headers,
        )
        assert response.status_code == 400

    def test_create_custom_method_duplicate(self, client, auth_headers):
        """Test creating custom method with duplicate name returns 400."""
        client.post(
            f"/api/delivery-methods/{TEST_YEAR}/custom",
            json={"name": "DHL"},
            headers=auth_headers,
        )
        response = client.post(
            f"/api/delivery-methods/{TEST_YEAR}/custom",
            json={"name": "DHL"},
            headers=auth_headers,
        )
        assert response.status_code == 400

    def test_delete_custom_method_success(self, client, auth_headers):
        """Test successful custom method deletion."""
        create_response = client.post(
            f"/api/delivery-methods/{TEST_YEAR}/custom",
            json={"name": "DHL"},
            headers=auth_headers,
        )
        method_id = create_response.get_json()["id"]

        delete_response = client.delete(
            f"/api/delivery-methods/custom/{method_id}", headers=auth_headers
        )
        assert delete_response.status_code == 204

        # Verify it's gone
        list_response = client.get(
            f"/api/delivery-methods/{TEST_YEAR}", headers=auth_headers
        )
        methods = list_response.get_json()
        assert len(methods) == 2
        assert not any(m["name"] == "DHL" for m in methods)

    def test_delete_custom_method_not_found(self, client, auth_headers):
        """Test deleting non-existent custom method returns 404."""
        response = client.delete(
            "/api/delivery-methods/custom/99999", headers=auth_headers
        )
        assert response.status_code == 404

    def test_delete_custom_method_default(self, client, auth_headers):
        """Test that default methods cannot be deleted."""
        list_response = client.get(
            f"/api/delivery-methods/{TEST_YEAR}", headers=auth_headers
        )
        methods = list_response.get_json()
        default_method = next(m for m in methods if m["is_default"])

        response = client.delete(
            f"/api/delivery-methods/custom/{default_method['id']}",
            headers=auth_headers,
        )
        assert response.status_code == 400
