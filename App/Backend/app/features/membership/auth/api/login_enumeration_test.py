"""POST /api/auth/login must not reveal which accounts exist (issue #995, audit F-6).

Unknown organization, unknown user, unknown super admin and a wrong password
all answer with the same status and body, and all of them run one bcrypt
check. A deactivated account is only reported after the correct password.
"""

from unittest import mock

import bcrypt
import pytest

from app import db, limiter
from app.core.config.constants import LOG_EVENT_AUTH_LOGIN_FAILED
from app.features.membership.auth.domain.password_verification import (
    DUMMY_PASSWORD_HASH,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

WRONG_PASSWORD = "WrongPass123!"
CORRECT_PASSWORD = "TestPass123!"


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Keep the "5 per 15 minutes" login limit from tripping across these tests."""
    limiter.storage.reset()
    yield
    limiter.storage.reset()


@pytest.fixture
def super_admin(app):
    """Create a super admin ``root`` with the password ``TestPass123!``."""
    with app.app_context():
        admin = SuperAdmin(username="root", email="root@example.com")
        admin.set_password(CORRECT_PASSWORD)
        db.session.add(admin)
        db.session.commit()


def _deactivate(username: str) -> None:
    """Mark an existing user as deactivated."""
    user = User.query.filter_by(username=username).one()
    user.is_active = False
    db.session.commit()


def _login(client, username, password, org_slug=None):
    """POST a login and return ``(status, json body)`` without the per-response timestamp."""
    payload = {"username": username, "password": password}
    if org_slug is not None:
        payload["org_slug"] = org_slug
    response = client.post("/api/auth/login", json=payload)
    body = response.get_json()
    body.pop("timestamp", None)
    return response.status_code, body


def _failures(client, org_slug):
    """Return the responses of every "invalid credentials" case, keyed by name."""
    return {
        "wrong_password": _login(client, "testuser", WRONG_PASSWORD, org_slug),
        "unknown_user": _login(client, "nobody", WRONG_PASSWORD, org_slug),
        "unknown_org": _login(client, "testuser", WRONG_PASSWORD, "no-such-org"),
        "super_admin_wrong_password": _login(client, "root", WRONG_PASSWORD),
        "unknown_super_admin": _login(client, "nobody", WRONG_PASSWORD),
    }


def test_unknown_accounts_and_wrong_password_get_identical_responses(
    client, test_user, test_organization, super_admin
):
    """Every failed-credentials case returns the same status and the same body."""
    results = _failures(client, test_organization["slug"])

    reference = results["wrong_password"]
    assert reference[0] == 401
    assert reference[1]["error_code"] == "auth.invalid_credentials"
    for name, result in results.items():
        assert result == reference, name


@pytest.mark.parametrize(
    ("username", "org_slug"),
    [
        ("nobody", "known"),
        ("testuser", "no-such-org"),
        ("nobody", None),
    ],
    ids=["unknown_user", "unknown_org", "unknown_super_admin"],
)
def test_unknown_account_still_runs_bcrypt_against_the_dummy_hash(
    client, test_user, test_organization, username, org_slug
):
    """An unknown account costs one bcrypt check, like a wrong password does."""
    slug = test_organization["slug"] if org_slug == "known" else org_slug

    with mock.patch("bcrypt.checkpw", wraps=bcrypt.checkpw) as checkpw:
        status, _ = _login(client, username, WRONG_PASSWORD, slug)

    assert status == 401
    checkpw.assert_called_once()
    assert checkpw.call_args.args[1] == DUMMY_PASSWORD_HASH.encode()


def test_deactivated_account_with_wrong_password_gets_the_generic_error(
    client, test_user, test_organization
):
    """A wrong password on a deactivated account looks like any wrong password."""
    slug = test_organization["slug"]
    expected = _login(client, "nobody", WRONG_PASSWORD, slug)
    _deactivate("testuser")

    assert _login(client, "testuser", WRONG_PASSWORD, slug) == expected


def test_deactivated_account_with_correct_password_reports_deactivation(
    client, test_user, test_organization
):
    """Only the correct password reveals that the account is deactivated."""
    _deactivate("testuser")

    status, body = _login(client, "testuser", CORRECT_PASSWORD, test_organization["slug"])

    assert status == 401
    assert body["error_code"] == "auth.account_deactivated"


def test_failed_login_is_still_logged_as_auth_login_failed(
    app, client, test_user, test_organization
):
    """The incident-response log line keeps firing for an unknown account."""
    with mock.patch.object(app.logger, "warning") as warning:
        _login(client, "nobody", WRONG_PASSWORD, test_organization["slug"])

    events = [call.kwargs.get("extra", {}).get("event") for call in warning.call_args_list]
    assert LOG_EVENT_AUTH_LOGIN_FAILED in events
