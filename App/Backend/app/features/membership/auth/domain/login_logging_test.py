"""``auth.login_succeeded`` for admin and super-admin logins (#1069, SD-06/SD-07).

Driven through ``POST /api/auth/login`` so the request passes the real WSGI
stack, including the trusted-proxy resolution of the client IP.
"""

from unittest import mock

import pytest

from app import db, limiter
from app.core.config.constants import (
    LOG_EVENT_AUTH_LOGIN_FAILED,
    LOG_EVENT_AUTH_LOGIN_SUCCEEDED,
)
from app.features.membership.auth.domain import login_logging
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.user_model import User
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

CLIENT_IP = "198.51.100.23"
ROOT_PASSWORD = "RootPass123!"


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Keep the "5 per 15 minutes" login limit from tripping across these tests."""
    limiter.storage.reset()
    yield
    limiter.storage.reset()


@pytest.fixture
def super_admin(app):
    """A super admin ``loginroot``; returns its id."""
    with app.app_context():
        admin = SuperAdmin(username="loginroot", email="loginroot@example.com")
        admin.set_password(ROOT_PASSWORD)
        db.session.add(admin)
        db.session.commit()
        return admin.id


def _login(client, username, password, org_slug=None, headers=None):
    payload = {"username": username, "password": password}
    if org_slug:
        payload["org_slug"] = org_slug
    return client.post(
        "/api/auth/login", json=payload, headers=headers, environ_base={"REMOTE_ADDR": CLIENT_IP}
    )


def _succeeded(caplog):
    return [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_AUTH_LOGIN_SUCCEEDED]


def _assert_no_pii(record, *secrets):
    dumped = str(record.__dict__)
    for secret in secrets:
        assert secret not in dumped


def test_admin_login_logs_ids_and_client_ip(client, admin_user, test_organization, caplog):
    with caplog.at_level("INFO"):
        response = _login(client, "adminuser", "AdminPass123!", test_organization["slug"])

    assert response.status_code == 200
    [record] = _succeeded(caplog)
    assert record.principal_type == "user"
    assert record.principal_id == str(admin_user["id"])
    assert record.role == "admin"
    assert record.organization_id == str(test_organization["id"])
    assert record.client_ip == CLIENT_IP
    _assert_no_pii(record, "adminuser", admin_user["email"], "AdminPass123!", response.get_json()["access_token"])


def test_super_admin_login_is_logged(client, super_admin, caplog):
    with caplog.at_level("INFO"):
        response = _login(client, "loginroot", ROOT_PASSWORD)

    assert response.status_code == 200
    [record] = _succeeded(caplog)
    assert record.principal_type == "super_admin"
    assert record.principal_id == str(super_admin)
    assert record.organization_id is None
    assert record.client_ip == CLIENT_IP
    _assert_no_pii(record, "loginroot", "loginroot@example.com", ROOT_PASSWORD)


def test_regular_user_login_is_not_logged(client, test_user, test_organization, caplog):
    with caplog.at_level("INFO"):
        response = _login(client, "testuser", "TestPass123!", test_organization["slug"])

    assert response.status_code == 200
    assert _succeeded(caplog) == []


def test_failed_admin_login_logs_no_success(client, admin_user, test_organization, caplog):
    with caplog.at_level("INFO"):
        response = _login(client, "adminuser", "WrongPass123!", test_organization["slug"])

    assert response.status_code == 401
    assert _succeeded(caplog) == []


def test_untrusted_forwarded_header_does_not_become_client_ip(client, super_admin, caplog):
    """TRUSTED_PROXIES is unset in tests: the socket peer wins over a client-chosen X-Forwarded-For."""
    with caplog.at_level("INFO"):
        _login(client, "loginroot", ROOT_PASSWORD, headers={"X-Forwarded-For": "1.2.3.4"})

    [record] = _succeeded(caplog)
    assert record.client_ip == CLIENT_IP


def test_no_success_event_when_token_issuing_fails(client, admin_user, test_organization, caplog):
    """The event means a login that really succeeded: it is written after the tokens exist."""
    with (
        mock.patch.object(AuthService, "generate_tokens", side_effect=RuntimeError("boom")),
        caplog.at_level("INFO"),
        pytest.raises(RuntimeError),
    ):
        _login(client, "adminuser", "AdminPass123!", test_organization["slug"])

    assert _succeeded(caplog) == []


def test_logging_failure_does_not_change_the_login_response(client, admin_user, test_organization, caplog):
    with (
        mock.patch.object(login_logging, "_write_privileged_login", side_effect=RuntimeError("broken logger")),
        caplog.at_level("INFO"),
    ):
        response = _login(client, "adminuser", "AdminPass123!", test_organization["slug"])

    assert response.status_code == 200
    assert "access_token" in response.get_json()
    assert any(getattr(r, "failed_event", None) == LOG_EVENT_AUTH_LOGIN_SUCCEEDED for r in caplog.records)


def test_deactivated_admin_with_correct_password_is_a_failure_not_a_success(
    app, client, admin_user, test_organization, caplog
):
    """Behaviour unchanged (#995): 401 auth.account_deactivated, logged as auth.login_failed only."""
    with app.app_context():
        user = db.session.get(User, admin_user["id"])
        user.is_active = False
        db.session.commit()

    with caplog.at_level("INFO"):
        response = _login(client, "adminuser", "AdminPass123!", test_organization["slug"])

    assert response.status_code == 401
    assert response.get_json()["error_code"] == "auth.account_deactivated"
    assert _succeeded(caplog) == []
    [failed] = [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_AUTH_LOGIN_FAILED]
    assert failed.error_code == "auth.account_deactivated"


UA_MARKER = "LoginUaMarker4711"
FIREFOX_UA = f"Mozilla/5.0 (X11; Linux x86_64; {UA_MARKER}) Gecko/20100101 Firefox/133.0"


def _failed(caplog):
    return [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_AUTH_LOGIN_FAILED]


def test_success_and_failure_carry_only_the_ua_family(client, super_admin, caplog):
    """#1076: ua_family, ua_major and ua_os; never the raw header."""
    headers = {"User-Agent": FIREFOX_UA}
    with caplog.at_level("INFO"):
        assert _login(client, "loginroot", ROOT_PASSWORD, headers=headers).status_code == 200
        assert _login(client, "loginroot", "WrongPass123!", headers=headers).status_code == 401

    [succeeded], [failed] = _succeeded(caplog), _failed(caplog)
    for record in (succeeded, failed):
        assert (record.ua_family, record.ua_major, record.ua_os) == ("firefox", 133, "linux")
        _assert_no_pii(record, UA_MARKER, FIREFOX_UA, "WrongPass123!", ROOT_PASSWORD)
    assert failed.client_ip == CLIENT_IP


def test_missing_user_agent_is_logged_as_empty(client, super_admin, caplog):
    with caplog.at_level("INFO"):
        _login(client, "loginroot", "WrongPass123!", headers={"User-Agent": ""})

    [failed] = _failed(caplog)
    assert (failed.ua_family, failed.ua_major, failed.ua_os) == ("empty", None, "other")


def test_failure_logging_error_does_not_change_the_401(client, super_admin, caplog):
    """auth.login_failed now goes through emit_safely (#1076): a broken logger never yields a 500."""
    with (
        mock.patch.object(login_logging, "_write_failure", side_effect=RuntimeError("broken logger")),
        caplog.at_level("INFO"),
    ):
        response = _login(client, "loginroot", "WrongPass123!")

    assert response.status_code == 401
    assert response.get_json()["error_code"] == "auth.invalid_credentials"
    assert any(getattr(r, "failed_event", None) == LOG_EVENT_AUTH_LOGIN_FAILED for r in caplog.records)


@pytest.mark.parametrize("org_slug", ["evil\nslug {\"event\": \"forged\"}", "x" * 5000])
def test_failure_logs_no_attacker_controlled_slug(client, org_slug, caplog):
    """#1076: the body's org_slug is logged only if slug-shaped (no line injection, no bloat)."""
    with caplog.at_level("INFO"):
        response = _login(client, "someone", "WrongPass123!", org_slug=org_slug)

    assert response.status_code == 401
    [failed] = _failed(caplog)
    assert failed.org_slug is None


def test_failure_keeps_a_real_slug(client, test_organization, caplog):
    with caplog.at_level("INFO"):
        _login(client, "someone", "WrongPass123!", org_slug=test_organization["slug"])

    [failed] = _failed(caplog)
    assert failed.org_slug == test_organization["slug"]
