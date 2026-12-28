"""Tests for GET /api/public/customer-portal/account/organizations."""

from app import db, limiter
from app.features.membership.customer_account.domain.models import (
    CustomerAccountOrgLink,
)


class TestCustomerAccountOrganizations:
    """Test cases for GET .../account/organizations."""

    def setup_method(self):
        limiter.storage.reset()

    def _register_and_get_headers(self, client, email="switcher@example.com"):
        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": email, "password": "SecurePass123!"},
        )
        token = response.get_json()["access_token"]
        return {"Authorization": f"Bearer {token}"}, response.get_json()["account"]["id"]

    def test_lists_linked_organizations(self, client, test_organization):
        headers, account_id = self._register_and_get_headers(client)
        db.session.add(
            CustomerAccountOrgLink(
                customer_account_id=account_id,
                organization_id=test_organization["id"],
            )
        )
        db.session.commit()

        response = client.get(
            "/api/public/customer-portal/account/organizations", headers=headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert len(data) == 1
        assert data[0]["slug"] == test_organization["slug"]
        assert data[0]["name"] == test_organization["name"]
        assert data[0]["claim_count"] == 0

    def test_requires_customer_account_token(self, client, auth_headers):
        response = client.get(
            "/api/public/customer-portal/account/organizations", headers=auth_headers
        )
        assert response.status_code == 403

    def test_returns_empty_list_for_an_account_with_no_links(self, client):
        headers, _ = self._register_and_get_headers(client)
        response = client.get(
            "/api/public/customer-portal/account/organizations", headers=headers
        )
        assert response.status_code == 200
        assert response.get_json() == []
