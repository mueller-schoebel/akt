"""Tests for refresh-token family revocation and the absolute session cap (AT-326).

Every login starts a *family* (``fid`` claim) and stamps ``auth_time``; rotation
carries both forward. Presenting a rotated-out refresh token after the grace
window revokes the whole family; inside the window it is treated as a multi-tab
race. A refresh beyond ``AUTH_SESSION_MAX_AGE`` ends the session.
"""

from datetime import UTC, datetime, timedelta

import pytest
from flask_jwt_extended import create_refresh_token, decode_token

from app import db
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.token_family import revoke_family
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

REFRESH_COOKIE = "refresh_token_cookie"
CSRF_COOKIE = "csrf_refresh_token"
AUTH_PATH = "/api/auth"


def _login(client, org):
    return client.post(
        "/api/auth/login",
        json={"username": "testuser", "password": "TestPass123!", "org_slug": org["slug"]},
    )


def _cookies(client):
    return (
        client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value,
        client.get_cookie(CSRF_COOKIE, path="/").value,
    )


def _put_cookies(client, refresh, csrf):
    client.set_cookie(REFRESH_COOKIE, refresh, path=AUTH_PATH)
    client.set_cookie(CSRF_COOKIE, csrf)


def _refresh(client):
    return client.post("/api/auth/refresh", headers={"X-CSRF-TOKEN": _cookies(client)[1]})


def _claims(app, token):
    with app.app_context():
        return decode_token(token)


def _age_revocation(app, jti, seconds=60):
    """Pretend the token was rotated out ``seconds`` ago (outside the grace window)."""
    with app.app_context():
        row = TokenBlacklist.query.filter_by(jti=jti).one()
        row.revoked_at = datetime.now(UTC) - timedelta(seconds=seconds)
        db.session.commit()


def _rotate_and_replay_late(app, client):
    """Login state present; rotate once, replay the old cookie after the grace window.

    Returns (old_claims, successor_refresh, successor_access, replay_response).
    """
    old_refresh, old_csrf = _cookies(client)
    successor_access = _refresh(client).get_json()["access_token"]
    successor_refresh, successor_csrf = _cookies(client)
    old_claims = _claims(app, old_refresh)
    _age_revocation(app, old_claims["jti"])
    _put_cookies(client, old_refresh, old_csrf)
    replay = _refresh(client)
    _put_cookies(client, successor_refresh, successor_csrf)
    return old_claims, successor_refresh, successor_access, replay


@pytest.fixture
def super_admin(app):
    with app.app_context():
        admin = SuperAdmin(username="familyroot", email="familyroot@example.com")
        admin.set_password("RootPass123!")
        db.session.add(admin)
        db.session.commit()
        admin_id = admin.id
    yield {"username": "familyroot", "password": "RootPass123!"}
    with app.app_context():
        TokenBlacklist.query.delete()
        SuperAdmin.query.filter_by(id=admin_id).delete()
        db.session.commit()


class TestFamilyClaims:
    def test_login_stamps_fid_and_auth_time_on_both_tokens(self, app, client, test_user, test_organization):
        body = _login(client, test_organization).get_json()
        access = _claims(app, body["access_token"])
        refresh = _claims(app, _cookies(client)[0])

        assert access["fid"] == refresh["fid"]
        assert len(access["fid"]) == 36
        assert access["auth_time"] == refresh["auth_time"]

    def test_each_login_starts_its_own_family(self, app, client, test_user, test_organization):
        _login(client, test_organization)
        first = _claims(app, _cookies(client)[0])["fid"]
        _login(client, test_organization)
        assert _claims(app, _cookies(client)[0])["fid"] != first

    def test_rotation_carries_fid_and_auth_time(self, app, client, test_user, test_organization):
        _login(client, test_organization)
        before = _claims(app, _cookies(client)[0])

        access = _refresh(client).get_json()["access_token"]

        for token in (access, _cookies(client)[0]):
            claims = _claims(app, token)
            assert claims["fid"] == before["fid"]
            assert claims["auth_time"] == before["auth_time"]
        assert _claims(app, _cookies(client)[0])["jti"] != before["jti"]

    def test_legacy_token_without_fid_gets_a_family_on_rotation(self, app, client, test_user, test_organization):
        _login(client, test_organization)
        with app.app_context():
            legacy = create_refresh_token(
                identity=str(test_user["id"]),
                additional_claims={
                    "username": "testuser",
                    "role": "admin",
                    "organization_id": str(test_organization["id"]),
                    "is_demo_org": False,
                },
            )
        csrf = _claims(app, legacy)["csrf"]
        _put_cookies(client, legacy, csrf)

        response = _refresh(client)

        assert response.status_code == 200
        rotated = _claims(app, _cookies(client)[0])
        assert rotated["fid"]
        assert rotated["auth_time"] == _claims(app, legacy)["iat"]


class TestReuseRevokesFamily:
    def test_late_replay_revokes_the_whole_family(self, app, client, test_user, test_organization):
        _login(client, test_organization)

        _, successor_refresh, successor_access, replay = _rotate_and_replay_late(app, client)

        assert replay.status_code == 401
        assert replay.get_json()["error_code"] == "auth.token_revoked"
        assert _refresh(client).status_code == 401  # successor refresh token is dead
        profile = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {successor_access}"})
        assert profile.status_code == 401  # and so is the successor access token

    def test_other_family_of_same_user_is_untouched(self, app, client, test_user, test_organization):
        _login(client, test_organization)
        other_refresh, other_csrf = _cookies(client)
        _login(client, test_organization)
        _rotate_and_replay_late(app, client)

        _put_cookies(client, other_refresh, other_csrf)

        assert _refresh(client).status_code == 200

    def test_reuse_is_logged_once_with_family_id_and_no_pii(self, app, client, test_user, test_organization, caplog):
        _login(client, test_organization)
        fid = _claims(app, _cookies(client)[0])["fid"]

        with caplog.at_level("WARNING"):
            _rotate_and_replay_late(app, client)

        records = [r for r in caplog.records if getattr(r, "event", None) == "jwt.refresh_reuse"]
        assert len(records) == 1
        assert records[0].family_id == fid
        assert "testuser" not in records[0].getMessage()
        assert not hasattr(records[0], "username")

    def test_replay_after_family_revocation_is_logged_as_blocked(self, app, client, test_user, test_organization, caplog):
        _login(client, test_organization)
        old_claims, *_ = _rotate_and_replay_late(app, client)
        with app.app_context():
            marker_count = TokenBlacklist.query.filter_by(family_id=old_claims["fid"], token_type="family").count()

        caplog.clear()
        with caplog.at_level("WARNING"):
            _refresh(client)  # successor, family already revoked

        events = [getattr(r, "event", None) for r in caplog.records]
        assert marker_count == 1
        assert "jwt.refresh_reuse_blocked" in events
        assert "jwt.refresh_reuse" not in events

    def test_super_admin_family_is_revoked_too(self, app, client, super_admin):
        client.post("/api/auth/login", json=super_admin)

        _, _, successor_access, replay = _rotate_and_replay_late(app, client)

        assert replay.status_code == 401
        assert _refresh(client).status_code == 401
        profile = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {successor_access}"})
        assert profile.status_code == 401

    def test_revoke_family_survives_concurrent_insert(self, app, client, test_user, test_organization, monkeypatch):
        fid = "11111111-1111-4111-8111-111111111111"
        expires = datetime.now(UTC) + timedelta(days=7)
        with app.app_context():
            assert revoke_family(fid, expires) is True
            monkeypatch.setattr(TokenBlacklist, "is_revoked", staticmethod(lambda jti, family_id=None: False))
            assert revoke_family(fid, expires) is False  # IntegrityError path
            assert TokenBlacklist.query.filter_by(jti=fid).count() == 1


class TestGraceWindow:
    def test_immediate_replay_is_a_race_not_a_reuse(self, app, client, test_user, test_organization, caplog):
        _login(client, test_organization)
        old_refresh, old_csrf = _cookies(client)
        _refresh(client)
        successor = _cookies(client)
        _put_cookies(client, old_refresh, old_csrf)

        with caplog.at_level("INFO"):
            replay = _refresh(client)
        _put_cookies(client, *successor)

        events = [getattr(r, "event", None) for r in caplog.records]
        assert replay.status_code == 401
        assert replay.get_json()["error_code"] == "auth.token_revoked"
        assert "jwt.refresh_race" in events
        assert not replay.headers.getlist("Set-Cookie")  # the live successor cookie must survive
        assert "jwt.refresh_reuse" not in events
        assert _refresh(client).status_code == 200  # family still alive

    def test_grace_window_is_configurable(self, app, client, test_user, test_organization):
        app.config["AUTH_REFRESH_REUSE_GRACE"] = timedelta(seconds=0)
        try:
            _login(client, test_organization)
            old_refresh, old_csrf = _cookies(client)
            _refresh(client)
            successor = _cookies(client)
            _put_cookies(client, old_refresh, old_csrf)
            _refresh(client)
            _put_cookies(client, *successor)

            assert _refresh(client).status_code == 401
        finally:
            app.config.pop("AUTH_REFRESH_REUSE_GRACE", None)


class TestAbsoluteSessionLifetime:
    def test_refresh_within_cap_succeeds(self, app, client, test_user, test_organization):
        _login(client, test_organization)

        assert _refresh(client).status_code == 200

    def test_refresh_beyond_cap_ends_the_session(self, app, client, test_user, test_organization):
        _login(client, test_organization)
        old_refresh, old_csrf = _cookies(client)
        app.config["AUTH_SESSION_MAX_AGE"] = timedelta(seconds=-1)
        try:
            response = _refresh(client)
        finally:
            app.config.pop("AUTH_SESSION_MAX_AGE", None)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.session_expired"
        set_cookies = " ".join(response.headers.getlist("Set-Cookie"))
        assert "Max-Age=0" in set_cookies or "Expires=Thu, 01 Jan 1970" in set_cookies
        _put_cookies(client, old_refresh, old_csrf)
        assert _refresh(client).status_code == 401  # the presented token was revoked

    def test_cap_is_measured_from_login_not_from_last_rotation(self, app, client, test_user, test_organization):
        _login(client, test_organization)
        auth_time = _claims(app, _cookies(client)[0])["auth_time"]
        _refresh(client)
        app.config["AUTH_SESSION_MAX_AGE"] = timedelta(seconds=-1)
        try:
            response = _refresh(client)
        finally:
            app.config.pop("AUTH_SESSION_MAX_AGE", None)

        assert response.get_json()["error_code"] == "auth.session_expired"
        assert auth_time > 0

    def test_default_cap_is_thirty_days(self):
        from app.core.config.config import Config

        assert timedelta(days=30) == Config.AUTH_SESSION_MAX_AGE
        assert timedelta(seconds=10) == Config.AUTH_REFRESH_REUSE_GRACE


class TestCustomerPortalFamilies:
    """Customer-portal tokens have their own families since #996 (cookie session, see customer_session_routes_test)."""

    def test_customer_tokens_carry_family_claims(self, app, client):
        data = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "family@example.com", "password": "SecurePass123!"},
        ).get_json()
        refresh = client.get_cookie("customer_refresh_token", path="/api/public/customer-portal/account/session")

        access_claims, refresh_claims = _claims(app, data["access_token"]), _claims(app, refresh.value)
        assert access_claims["fid"] == refresh_claims["fid"]
        assert access_claims["auth_time"] == refresh_claims["auth_time"]

    def test_customer_logout_revokes_only_its_own_family(self, app, client, test_user, test_organization):
        admin_access = _login(client, test_organization).get_json()["access_token"]
        data = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "family2@example.com", "password": "SecurePass123!"},
        ).get_json()
        headers = {"Authorization": f"Bearer {data['access_token']}"}
        client.post("/api/public/customer-portal/account/logout", headers=headers)

        replay = client.get("/api/public/customer-portal/account/organizations", headers=headers)

        assert replay.status_code == 401
        with app.app_context():
            families = {row.jti for row in TokenBlacklist.query.filter_by(token_type="family")}
        assert families == {_claims(app, data["access_token"])["fid"]}
        assert _claims(app, admin_access)["fid"] not in families


class TestLogoutRevokesFamily:
    """Logout ends the whole session family, not just the presented tokens."""

    def _logout(self, client, access=None):
        headers = {"X-CSRF-TOKEN": _cookies(client)[1]}
        if access:
            headers["Authorization"] = f"Bearer {access}"
        return client.post("/api/auth/logout", headers=headers)

    def test_logout_revokes_earlier_access_token_of_same_family(self, app, client, test_user, test_organization):
        first_access = _login(client, test_organization).get_json()["access_token"]
        second_access = _refresh(client).get_json()["access_token"]
        assert _claims(app, first_access)["fid"] == _claims(app, second_access)["fid"]

        assert self._logout(client, second_access).status_code == 200

        resp = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {first_access}"})
        assert resp.status_code == 401
        assert resp.get_json()["error_code"] == "auth.token_revoked"

    def test_cookie_only_logout_revokes_the_family(self, app, client, test_user, test_organization):
        _login(client, test_organization)
        access = _refresh(client).get_json()["access_token"]

        assert self._logout(client).status_code == 200

        resp = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {access}"})
        assert resp.status_code == 401
        assert resp.get_json()["error_code"] == "auth.token_revoked"

    def test_logout_leaves_other_sessions_of_same_user_alive(self, app, client, test_user, test_organization):
        other_access = _login(client, test_organization).get_json()["access_token"]
        this_access = _login(client, test_organization).get_json()["access_token"]

        assert self._logout(client, this_access).status_code == 200

        assert client.get("/api/auth/profile", headers={"Authorization": f"Bearer {other_access}"}).status_code == 200
