"""Tests for the notification-preferences (HAP-43) routes."""

import pytest

from app import limiter

URL = "/api/public/customer-portal/account/notification-preferences"


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Reset Flask-Limiter's in-memory counters around each test in this file.

    Same rationale as push_routes_test.py's fixture of the same name: the
    session-scoped `app` fixture means the Limiter's in-memory storage
    persists across every test in the whole pytest session — this file
    calls register several times per test file, which would otherwise
    accumulate toward the shared "10 per minute" limit.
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


class TestGetNotificationPreferences:
    """Test cases for GET .../account/notification-preferences."""

    def test_defaults_to_win_on_and_door_open_off(self, client):
        """A freshly registered account gets win pushes but not door-open pushes."""
        headers = _register_and_get_headers(client)

        response = client.get(URL, headers=headers)

        assert response.status_code == 200
        assert response.get_json() == {
            "notify_on_win": True,
            "notify_on_door_open": False,
        }

    def test_requires_customer_account_token(self, client, auth_headers):
        """A regular org User token is rejected."""
        response = client.get(URL, headers=auth_headers)

        assert response.status_code == 403

    def test_requires_authentication(self, client):
        """No token at all is rejected."""
        response = client.get(URL)

        assert response.status_code == 401


class TestUpdateNotificationPreferences:
    """Test cases for PUT .../account/notification-preferences."""

    def test_disables_win_notifications(self, client):
        """Setting notify_on_win=false is persisted and reflected in a re-read."""
        headers = _register_and_get_headers(client)

        response = client.put(URL, json={"notify_on_win": False}, headers=headers)

        assert response.status_code == 200
        assert response.get_json()["notify_on_win"] is False

        reread = client.get(URL, headers=headers)
        assert reread.get_json()["notify_on_win"] is False

    def test_enables_door_open_without_touching_win(self, client):
        """A partial update only changes the given flag."""
        headers = _register_and_get_headers(client)

        response = client.put(URL, json={"notify_on_door_open": True}, headers=headers)

        assert response.status_code == 200
        assert response.get_json() == {
            "notify_on_win": True,
            "notify_on_door_open": True,
        }

    def test_rejects_an_empty_payload(self, client):
        """A payload with neither flag returns 400 with a specific error_code."""
        headers = _register_and_get_headers(client)

        response = client.put(URL, json={}, headers=headers)

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "notification_preferences.empty_update"

    def test_rejects_a_non_boolean_value(self, client):
        """A non-boolean flag value fails schema validation."""
        headers = _register_and_get_headers(client)

        response = client.put(URL, json={"notify_on_win": "yes"}, headers=headers)

        assert response.status_code == 400

    def test_requires_customer_account_token(self, client, auth_headers):
        """A regular org User token is rejected."""
        response = client.put(URL, json={"notify_on_win": False}, headers=auth_headers)

        assert response.status_code == 403
