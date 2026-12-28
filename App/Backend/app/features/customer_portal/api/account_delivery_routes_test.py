"""Tests for the delivery-preference and change-request withdrawal routes (HAP-44)."""

import pytest

from app import limiter
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import WinningNumber
from app.features.membership.customer_account.api.routes_test import (
    _seed_assignment_for_account,
)
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod

BASE = "/api/public/customer-portal/account"


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Reset Flask-Limiter's in-memory counters (see routes_test.py's fixture)."""
    limiter.storage.reset()
    yield
    limiter.storage.reset()


def _register(client, email="buyer@example.com"):
    response = client.post(
        f"{BASE}/register", json={"email": email, "password": "SecurePass123!"}
    )
    data = response.get_json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["account"]["id"]


class TestDeliveryPreferenceRoutes:
    """Test cases for GET/PUT .../account/delivery-preference/<org_slug>."""

    def test_put_then_get_roundtrip(self, client, test_organization):
        """A stored preference is returned and applied to the 'offen' assignment."""
        headers, account_id = _register(client)
        assignment_id = _seed_assignment_for_account(test_organization["id"], account_id)
        url = f"{BASE}/delivery-preference/{test_organization['slug']}"

        put_response = client.put(url, json={"delivery_method": "Abholung"}, headers=headers)
        get_response = client.get(url, headers=headers)
        assignments = client.get(
            f"{BASE}/assignments/{test_organization['slug']}", headers=headers
        ).get_json()

        assert put_response.status_code == 200
        assert put_response.get_json()["applied_count"] == 1
        assert get_response.get_json()["preferred_delivery_method"] == "Abholung"
        assert set(get_response.get_json()["available_methods"]) == {"Versand", "Abholung"}
        assert next(a for a in assignments if a["id"] == assignment_id)[
            "delivery_method"
        ] == "Abholung"

    def test_put_invalid_method_returns_400(self, client, test_organization):
        """An unconfigured method name is rejected with its error code."""
        headers, account_id = _register(client)
        _seed_assignment_for_account(test_organization["id"], account_id)

        response = client.put(
            f"{BASE}/delivery-preference/{test_organization['slug']}",
            json={"delivery_method": "Brieftaube"},
            headers=headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "draw_assignment.delivery_method_invalid"

    def test_requires_customer_account_token(self, client, test_organization, auth_headers):
        """A regular org User token is rejected."""
        response = client.get(
            f"{BASE}/delivery-preference/{test_organization['slug']}", headers=auth_headers
        )

        assert response.status_code == 403


class TestWithdrawChangeRequestRoute:
    """Test cases for DELETE .../account/assignments/<org_slug>/<id>/change-request."""

    def test_withdraws_pending_request(self, client, test_organization):
        """A pending request on a 'problem' assignment is cleared."""
        headers, account_id = _register(client)
        assignment_id = _seed_assignment_for_account(
            test_organization["id"], account_id, status="problem"
        )
        url = f"{BASE}/assignments/{test_organization['slug']}/{assignment_id}"
        client.put(url, json={"delivery_method": "Abholung"}, headers=headers)

        response = client.delete(f"{url}/change-request", headers=headers)

        assert response.status_code == 200
        assert response.get_json()["pending_change_request"] is None

    def test_without_pending_request_returns_400(self, client, test_organization):
        """Nothing to withdraw yields no_pending_change."""
        headers, account_id = _register(client)
        assignment_id = _seed_assignment_for_account(test_organization["id"], account_id)

        response = client.delete(
            f"{BASE}/assignments/{test_organization['slug']}/{assignment_id}/change-request",
            headers=headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "draw_assignment.no_pending_change"


class TestClaimWithPreference:
    """Test cases for POST .../account/claim/<org_slug> with preferred_delivery_method."""

    def _seed(self, org_id):
        session = get_org_session(org_id)
        wn = WinningNumber(customer_id=None, number=1, year=2026)
        session.add_all([wn, DeliveryMethod(year=2026, name="Abholung", is_default=True)])
        session.commit()
        claim_secret = str(wn.claim_secret)
        session.close()
        return claim_secret

    def test_stores_preference_on_claim(self, client, test_organization):
        """A valid preference is stored alongside the claim."""
        headers, _ = _register(client)
        claim_secret = self._seed(test_organization["id"])

        response = client.post(
            f"{BASE}/claim/{test_organization['slug']}",
            json={
                "claim_secret": claim_secret,
                "winning_number": 1,
                "preferred_delivery_method": "Abholung",
            },
            headers=headers,
        )
        preference = client.get(
            f"{BASE}/delivery-preference/{test_organization['slug']}", headers=headers
        ).get_json()

        assert response.status_code == 200
        assert preference["preferred_delivery_method"] == "Abholung"

    def test_invalid_preference_rejects_before_claiming(self, client, test_organization):
        """An invalid preference fails with 400 and leaves the ticket unclaimed."""
        headers, _ = _register(client)
        claim_secret = self._seed(test_organization["id"])

        response = client.post(
            f"{BASE}/claim/{test_organization['slug']}",
            json={
                "claim_secret": claim_secret,
                "winning_number": 1,
                "preferred_delivery_method": "Brieftaube",
            },
            headers=headers,
        )

        assert response.status_code == 400
        session = get_org_session(test_organization["id"])
        assert session.query(WinningNumber).filter_by(number=1).one().customer_id is None
        session.close()
