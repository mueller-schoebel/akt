"""Tests for the customer-account/org-data deletion (HAP-50) routes."""

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.api.customer_auth_cookies import (
    CUSTOMER_CSRF_COOKIE,
    CUSTOMER_REFRESH_COOKIE,
)
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.organization.domain.organization_model import Organization


def _register_and_get_headers(client, email="buyer@example.com"):
    response = client.post(
        "/api/public/customer-portal/account/register",
        json={"email": email, "password": "SecurePass123!"},
    )
    data = response.get_json()
    token = data["access_token"]
    return {"Authorization": f"Bearer {token}"}, data["account"]["id"]


SESSION_COOKIES = {CUSTOMER_REFRESH_COOKIE, CUSTOMER_CSRF_COOKIE}


def _cleared_cookies(response) -> set[str]:
    """Names of the cookies the response deletes."""
    return {
        header.split("=", 1)[0]
        for header in response.headers.getlist("Set-Cookie")
        if "Max-Age=0" in header
    }


class TestDeleteAccount:
    """Test cases for DELETE .../account."""

    def test_deletes_the_calling_account(self, client, app):
        """A 204 response, and the account is actually gone."""
        headers, account_id = _register_and_get_headers(client)

        response = client.delete(
            "/api/public/customer-portal/account/account", headers=headers
        )

        assert response.status_code == 204
        with app.app_context():
            assert db.session.get(CustomerAccount, account_id) is None

    def test_unauthenticated_gets_401(self, client):
        """No Authorization header at all gets 401."""
        response = client.delete("/api/public/customer-portal/account/account")

        assert response.status_code == 401


class TestDeleteOrgData:
    """Test cases for DELETE .../account/org-data/<org_slug>."""

    def test_hard_deletes_customer_with_no_history(self, client, app, test_organization):
        """A linked Customer with no draw history is hard-deleted."""
        headers, account_id = _register_and_get_headers(client, email="orgdata@example.com")
        with app.app_context():
            session = get_org_session(test_organization["id"])
            customer = Customer(
                first_name="Erika", last_name="Muster", portal_account_id=account_id
            )
            session.add(customer)
            session.commit()
            customer_id = customer.id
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

        response = client.delete(
            f"/api/public/customer-portal/account/account/org-data/{test_organization['slug']}",
            headers=headers,
        )

        assert response.status_code == 200
        assert response.get_json() == {
            "deleted": True,
            "anonymized": False,
            "account_deleted": True,
        }
        # The login is gone with its last organization (#84): so is its session.
        assert _cleared_cookies(response) == SESSION_COOKIES
        with app.app_context():
            session = get_org_session(test_organization["id"])
            assert session.get(Customer, customer_id) is None
            session.close()
            assert db.session.get(CustomerAccount, account_id) is None

    def test_kept_login_keeps_its_session(self, client, app, test_organization):
        """Nothing erased, login kept: the session cookies are not deleted."""
        headers, account_id = _register_and_get_headers(client, email="kept84@example.com")

        response = client.delete(
            f"/api/public/customer-portal/account/account/org-data/{test_organization['slug']}",
            headers=headers,
        )

        assert response.status_code == 200
        assert response.get_json() == {
            "deleted": False,
            "anonymized": False,
            "account_deleted": False,
        }
        assert _cleared_cookies(response) == set()
        with app.app_context():
            assert db.session.get(CustomerAccount, account_id) is not None

    def test_only_the_deletion_works_while_the_pwa_is_switched_off(
        self, client, app, test_organization
    ):
        """The org's other endpoints answer organization.pwa_disabled, the deletion still deletes."""
        headers, account_id = _register_and_get_headers(client, email="pwaoff@example.com")
        org_id, slug = test_organization["id"], test_organization["slug"]
        secret = "11111111-2222-3333-4444-555555555555"
        with app.app_context():
            session = get_org_session(org_id)
            customer = Customer(
                first_name="Erika", last_name="Muster", portal_account_id=account_id
            )
            session.add(customer)
            session.flush()
            session.add(
                WinningNumber(customer_id=customer.id, number=7, year=2026, claim_secret=secret)
            )
            session.commit()
            customer_id = customer.id
            session.close()
            db.session.add(
                CustomerAccountOrgLink(customer_account_id=account_id, organization_id=org_id)
            )
            db.session.get(Organization, org_id).pwa_enabled = False
            db.session.commit()
        base = "/api/public/customer-portal"
        contact = {
            "first_name": "Eva",
            "last_name": "Neu",
            "street": "Weg 1",
            "city": "Ulm",
            "postal_code": "89073",
        }

        # Before the deletion: it also deletes the login.
        for method, path, body in (
            ("GET", f"calendar/{slug}", None),
            ("GET", f"organization/{slug}", None),
            ("GET", f"account/contact/{slug}", None),
            ("PUT", f"account/contact/{slug}", contact),
            ("GET", f"account/assignments/{slug}", None),
            (
                "POST",
                f"account/claim/{slug}",
                {"claim_secret": secret, "winning_number": 7},
            ),
        ):
            blocked = client.open(f"{base}/{path}", method=method, json=body, headers=headers)
            assert blocked.status_code == 403, (method, path)
            assert blocked.get_json()["error_code"] == "organization.pwa_disabled"

        response = client.delete(f"{base}/account/account/org-data/{slug}", headers=headers)

        assert response.status_code == 200
        assert response.get_json() == {
            "deleted": True,
            "anonymized": False,
            "account_deleted": True,
        }
        with app.app_context():
            session = get_org_session(org_id)
            assert session.get(Customer, customer_id) is None
            session.close()

    def test_is_rate_limited(self, client, test_organization):
        """Each call scans every organization's schema: 10 per minute."""
        headers, _ = _register_and_get_headers(client, email="limit84@example.com")
        url = f"/api/public/customer-portal/account/account/org-data/{test_organization['slug']}"

        codes = [client.delete(url, headers=headers).status_code for _ in range(11)]

        assert codes == [200] * 10 + [429]

    def test_unknown_org_slug_returns_404(self, client):
        """An unknown org slug returns 404 organization.not_found."""
        headers, _ = _register_and_get_headers(client, email="orgdatanf@example.com")

        response = client.delete(
            "/api/public/customer-portal/account/account/org-data/does-not-exist",
            headers=headers,
        )

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "organization.not_found"

    def test_unauthenticated_gets_401(self, client, test_organization):
        """No Authorization header at all gets 401."""
        response = client.delete(
            f"/api/public/customer-portal/account/account/org-data/{test_organization['slug']}"
        )

        assert response.status_code == 401
