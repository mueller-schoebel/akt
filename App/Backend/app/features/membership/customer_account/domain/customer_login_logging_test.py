"""``customer_auth.login_failed`` for the customer-account login (#1069, SD-02)."""

import pytest

from app import limiter
from app.core.config.constants import LOG_EVENT_CUSTOMER_AUTH_LOGIN_FAILED

BASE = "/api/public/customer-portal/account"
CLIENT_IP = "192.0.2.44"
EMAIL = "loginlog.buyer@example.com"
PASSWORD = "SecurePass123!"
WRONG_PASSWORD = "WrongPass123!"


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Keep the shared "10 per minute" limit from tripping across these tests."""
    limiter.storage.reset()
    yield
    limiter.storage.reset()


def _login(client, email, password, headers=None):
    return client.post(
        f"{BASE}/login",
        json={"email": email, "password": password},
        headers=headers,
        environ_base={"REMOTE_ADDR": CLIENT_IP},
    )


def _failures(caplog):
    return [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_CUSTOMER_AUTH_LOGIN_FAILED]


@pytest.fixture
def account(client):
    response = client.post(f"{BASE}/register", json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 201


@pytest.mark.parametrize(("email", "password"), [(EMAIL, WRONG_PASSWORD), ("nobody@example.com", WRONG_PASSWORD)])
def test_failed_login_is_logged_without_email(client, account, caplog, email, password):
    with caplog.at_level("INFO"):
        response = _login(client, email, password)

    assert response.status_code == 401
    [record] = _failures(caplog)
    assert record.principal_type == "customer_account"
    assert record.client_ip == CLIENT_IP
    assert record.outcome == "failed"
    assert record.error_code == "customer_account.invalid_credentials"
    dumped = str(record.__dict__)
    assert email not in dumped
    assert password not in dumped


def test_unknown_and_wrong_password_get_identical_responses(client, account):
    """The new log line changes nothing visible: same status and body (#1002)."""
    wrong = _login(client, EMAIL, WRONG_PASSWORD)
    unknown = _login(client, "nobody@example.com", WRONG_PASSWORD)

    def strip(response):
        body = response.get_json()
        body.pop("timestamp", None)
        return response.status_code, body

    assert strip(wrong) == strip(unknown)


def test_successful_login_logs_no_failure(client, account, caplog):
    with caplog.at_level("INFO"):
        response = _login(client, EMAIL, PASSWORD)

    assert response.status_code == 200
    assert _failures(caplog) == []


def test_untrusted_forwarded_header_does_not_become_client_ip(client, account, caplog):
    with caplog.at_level("INFO"):
        _login(client, EMAIL, WRONG_PASSWORD, headers={"X-Forwarded-For": "1.2.3.4"})

    [record] = _failures(caplog)
    assert record.client_ip == CLIENT_IP


def test_failure_carries_only_the_ua_family(client, account, caplog):
    """#1076: iOS Safari becomes safari/17/ios; the raw header never reaches the log."""
    marker = "CustomerUaMarker4711"
    user_agent = (
        f"Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X; {marker}) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/17.6 Mobile/15E148 Safari/604.1"
    )
    with caplog.at_level("INFO"):
        _login(client, EMAIL, WRONG_PASSWORD, headers={"User-Agent": user_agent})

    [record] = _failures(caplog)
    assert (record.ua_family, record.ua_major, record.ua_os) == ("safari", 17, "ios")
    dumped = str(record.__dict__)
    assert marker not in dumped
    assert WRONG_PASSWORD not in dumped
