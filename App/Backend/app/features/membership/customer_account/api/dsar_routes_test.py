"""Tests for the DSAR export routes (DSGVO-15-20-01/02)."""

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.models import (
    CustomerAccountOrgLink,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


def _register_and_get_headers(client, email="buyer@example.com"):
    response = client.post(
        "/api/public/customer-portal/account/register",
        json={"email": email, "password": "SecurePass123!"},
    )
    data = response.get_json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["account"]["id"]


class TestExportMe:
    """Test cases for GET .../account/export-me."""

    def test_bundles_account_org_and_push_data(self, client, app, test_organization):
        """The export includes the account, its linked org's data, and its push subscriptions."""
        headers, account_id = _register_and_get_headers(client, email="dsar@example.com")
        with app.app_context():
            session = get_org_session(test_organization["id"])
            customer = Customer(
                first_name="Erika", last_name="Muster", portal_account_id=account_id
            )
            session.add(customer)
            session.flush()
            session.add(WinningNumber(customer_id=customer.id, number=7, year=2026))
            session.commit()
            session.close()

            organization = Organization.query.filter_by(
                slug=test_organization["slug"]
            ).first()
            db.session.add(
                CustomerAccountOrgLink(
                    customer_account_id=account_id, organization_id=organization.id
                )
            )
            db.session.commit()

        client.post(
            "/api/public/customer-portal/account/push/subscribe",
            json={
                "endpoint": "https://fcm.googleapis.com/fcm/send/dsar",
                "keys": {"p256dh": "pub-key", "auth": "auth-secret"},
            },
            headers=headers,
        )

        response = client.get(
            "/api/public/customer-portal/account/export-me", headers=headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["account"]["email"] == "dsar@example.com"
        assert len(data["organizations"]) == 1
        assert data["organizations"][0]["customer"]["first_name"] == "Erika"
        assert len(data["organizations"][0]["customer"]["winning_numbers"]) == 1
        assert len(data["push_subscriptions"]) == 1
        assert set(data["push_subscriptions"][0]) == {
            "user_agent",
            "created_at",
            "consent_timestamp",
        }

    def test_covers_an_org_with_its_pwa_switched_off(self, client, app, test_organization):
        """The PWA switch of an org does not remove its data from the export."""
        headers, account_id = _register_and_get_headers(client, email="dsaroff@example.com")
        with app.app_context():
            session = get_org_session(test_organization["id"])
            session.add(
                Customer(first_name="Erika", last_name="Muster", portal_account_id=account_id)
            )
            session.commit()
            session.close()
            db.session.get(Organization, test_organization["id"]).pwa_enabled = False
            db.session.commit()

        response = client.get(
            "/api/public/customer-portal/account/export-me", headers=headers
        )

        assert response.status_code == 200
        (organization,) = response.get_json()["organizations"]
        assert organization["customer"]["first_name"] == "Erika"

    def test_unauthenticated_gets_401(self, client):
        """No Authorization header at all gets 401."""
        response = client.get("/api/public/customer-portal/account/export-me")

        assert response.status_code == 401


class TestAdminExport:
    """Test cases for GET /api/admin/customer-accounts/<id>/export."""

    def test_super_admin_can_export(self, client, app):
        """A Super-Admin can export any account's data by id."""
        with app.app_context():
            super_admin = SuperAdmin(username="rootadmin", email="rootadmin@example.com")
            super_admin.set_password("RootPass123!")
            db.session.add(super_admin)
            db.session.commit()
            tokens = AuthService.generate_tokens(super_admin)
        super_admin_headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        _headers, account_id = _register_and_get_headers(
            client, email="admindsar@example.com"
        )

        response = client.get(
            f"/api/admin/customer-accounts/{account_id}/export",
            headers=super_admin_headers,
        )

        assert response.status_code == 200
        assert response.get_json()["account"]["email"] == "admindsar@example.com"

    def test_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403."""
        import uuid

        response = client.get(
            f"/api/admin/customer-accounts/{uuid.uuid4()}/export",
            headers=admin_auth_headers,
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_unknown_account_returns_404(self, client, app):
        """An unknown account id returns 404 customer_account.not_found."""
        import uuid

        with app.app_context():
            super_admin = SuperAdmin(username="rootadmin2", email="rootadmin2@example.com")
            super_admin.set_password("RootPass123!")
            db.session.add(super_admin)
            db.session.commit()
            tokens = AuthService.generate_tokens(super_admin)
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        response = client.get(
            f"/api/admin/customer-accounts/{uuid.uuid4()}/export", headers=headers
        )

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "customer_account.not_found"
