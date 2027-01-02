"""Tests for the push-subscription (HAP-27) routes."""

from datetime import datetime, timedelta

import pytest

from app import limiter


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Reset Flask-Limiter's in-memory counters around each test in this file.

    Same rationale as customer_account/api/routes_test.py's fixture of the
    same name: the session-scoped `app` fixture means the Limiter's
    in-memory storage persists across every test in the whole pytest
    session — this file calls register several times per test file, which
    would otherwise accumulate toward the shared "10 per minute" limit.
    """
    limiter.storage.reset()
    yield
    limiter.storage.reset()


def _register_and_get_headers(client, email="buyer@example.com"):
    response = client.post(
        "/api/public/customer-portal/account/register",
        json={"email": email, "password": "SecurePass123!"},
    )
    token = response.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestPushSubscribe:
    """Test cases for POST .../account/push/subscribe."""

    def test_creates_a_subscription(self, client):
        """A valid subscription payload returns 200 with the stored subscription."""
        headers = _register_and_get_headers(client)

        response = client.post(
            "/api/public/customer-portal/account/push/subscribe",
            json={
                "endpoint": "https://fcm.googleapis.com/fcm/send/abc",
                "keys": {"p256dh": "pub-key", "auth": "auth-secret"},
            },
            headers=headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["endpoint"] == "https://fcm.googleapis.com/fcm/send/abc"
        assert datetime.fromisoformat(data["created_at"]).utcoffset() == timedelta(0)

    def test_requires_customer_account_token(self, client, auth_headers):
        """A regular org User token is rejected."""
        response = client.post(
            "/api/public/customer-portal/account/push/subscribe",
            json={
                "endpoint": "https://fcm.googleapis.com/fcm/send/abc",
                "keys": {"p256dh": "pub-key", "auth": "auth-secret"},
            },
            headers=auth_headers,
        )

        assert response.status_code == 403

    def test_rejects_missing_endpoint(self, client):
        """A payload missing the required endpoint field returns 400."""
        headers = _register_and_get_headers(client)

        response = client.post(
            "/api/public/customer-portal/account/push/subscribe",
            json={"keys": {"p256dh": "pub-key", "auth": "auth-secret"}},
            headers=headers,
        )

        assert response.status_code == 400

    def test_rejects_a_non_https_endpoint(self, client):
        """A non-https:// endpoint returns 400 with the service's error_code."""
        headers = _register_and_get_headers(client)

        response = client.post(
            "/api/public/customer-portal/account/push/subscribe",
            json={
                "endpoint": "http://push.example.com/abc",
                "keys": {"p256dh": "pub-key", "auth": "auth-secret"},
            },
            headers=headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "push_subscription.invalid"

    @pytest.mark.parametrize(
        "endpoint",
        [
            "https://169.254.169.254/latest/meta-data/",
            "https://evil.example/x",
            "https://fcm.googleapis.com.evil.com/x",
        ],
    )
    def test_rejects_an_endpoint_outside_the_push_service_allowlist(self, client, endpoint):
        """Non-push-service hosts return 400 push.endpoint_not_allowed (#993, F-4)."""
        headers = _register_and_get_headers(client)

        response = client.post(
            "/api/public/customer-portal/account/push/subscribe",
            json={"endpoint": endpoint, "keys": {"p256dh": "pub-key", "auth": "auth-secret"}},
            headers=headers,
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "push.endpoint_not_allowed"

    def test_rejects_an_endpoint_owned_by_another_account(self, client):
        """Another account's endpoint is not moved: 409, owner keeps it (#993, F-11)."""
        headers1 = _register_and_get_headers(client, email="first@example.com")
        headers2 = _register_and_get_headers(client, email="second@example.com")
        payload = {
            "endpoint": "https://fcm.googleapis.com/fcm/send/shared",
            "keys": {"p256dh": "pub-key", "auth": "auth-secret"},
        }
        client.post(
            "/api/public/customer-portal/account/push/subscribe",
            json=payload,
            headers=headers1,
        )

        response = client.post(
            "/api/public/customer-portal/account/push/subscribe",
            json=payload,
            headers=headers2,
        )

        assert response.status_code == 409
        assert response.get_json()["error_code"] == "push_subscription.owned_by_other_account"
        # account1 still owns it — unsubscribing under account1 succeeds.
        unsub = client.post(
            "/api/public/customer-portal/account/push/unsubscribe",
            json={"endpoint": "https://fcm.googleapis.com/fcm/send/shared"},
            headers=headers1,
        )
        assert unsub.status_code in (200, 204)


class TestPushUnsubscribe:
    """Test cases for POST .../account/push/unsubscribe."""

    def test_removes_the_subscription(self, client):
        """Unsubscribing an existing endpoint returns 204."""
        headers = _register_and_get_headers(client)
        client.post(
            "/api/public/customer-portal/account/push/subscribe",
            json={
                "endpoint": "https://fcm.googleapis.com/fcm/send/abc",
                "keys": {"p256dh": "pub-key", "auth": "auth-secret"},
            },
            headers=headers,
        )

        response = client.post(
            "/api/public/customer-portal/account/push/unsubscribe",
            json={"endpoint": "https://fcm.googleapis.com/fcm/send/abc"},
            headers=headers,
        )

        assert response.status_code == 204

    def test_returns_404_for_unknown_endpoint(self, client):
        """Unsubscribing an endpoint that was never subscribed returns 404."""
        headers = _register_and_get_headers(client)

        response = client.post(
            "/api/public/customer-portal/account/push/unsubscribe",
            json={"endpoint": "https://fcm.googleapis.com/fcm/send/nope"},
            headers=headers,
        )

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "push_subscription.not_found"

    def test_requires_customer_account_token(self, client, auth_headers):
        """A regular org User token is rejected."""
        response = client.post(
            "/api/public/customer-portal/account/push/unsubscribe",
            json={"endpoint": "https://fcm.googleapis.com/fcm/send/abc"},
            headers=auth_headers,
        )

        assert response.status_code == 403
