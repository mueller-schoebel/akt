"""Tests for the HttpOnly refresh-token cookie flow (AT-285).

The refresh token never appears in a JSON body: login/register/demo-start/
refresh deliver it as an HttpOnly, SameSite cookie scoped to ``/api/auth``,
protected by a double-submit CSRF token (``csrf_refresh_token`` cookie +
``X-CSRF-TOKEN`` header). ``/refresh`` rotates the refresh token and revokes
the old one; ``/logout`` revokes it and deletes the cookie.
"""

from datetime import timedelta

import pytest
from flask_jwt_extended import create_access_token, decode_token

from app import db
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

REFRESH_COOKIE = "refresh_token_cookie"
CSRF_COOKIE = "csrf_refresh_token"
CSRF_HEADER = "X-CSRF-TOKEN"
AUTH_PATH = "/api/auth"


def _login(client, org):
    return client.post(
        "/api/auth/login",
        json={"username": "testuser", "password": "TestPass123!", "org_slug": org["slug"]},
    )


def _csrf_headers(client):
    return {CSRF_HEADER: client.get_cookie(CSRF_COOKIE, path="/").value}


def _set_cookie_headers(response):
    return response.headers.getlist("Set-Cookie")


def _refresh_set_cookie(response):
    return next(h for h in _set_cookie_headers(response) if h.startswith(f"{REFRESH_COOKIE}="))


def _is_deleted(set_cookie_header):
    return "Expires=Thu, 01 Jan 1970" in set_cookie_header or "Max-Age=0" in set_cookie_header


def _deletes_both_cookies(response):
    headers = _set_cookie_headers(response)
    refresh = [h for h in headers if h.startswith(f"{REFRESH_COOKIE}=")]
    csrf = [h for h in headers if h.startswith(f"{CSRF_COOKIE}=")]
    return bool(refresh and csrf) and all(_is_deleted(h) for h in refresh + csrf)


def _refresh_jti(client, app):
    with app.app_context():
        return decode_token(client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value)["jti"]


def _is_revoked(app, jti):
    with app.app_context():
        return TokenBlacklist.is_jti_blacklisted(jti)


def _replay_setup(client, org):
    """Login, rotate once, then put the rotated-out cookie pair back. Returns the CSRF headers."""
    _login(client, org)
    old_cookie = client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value
    old_csrf = _csrf_headers(client)
    client.post("/api/auth/refresh", headers=old_csrf)
    client.set_cookie(REFRESH_COOKIE, old_cookie, path="/api/auth")
    client.set_cookie(CSRF_COOKIE, old_csrf[CSRF_HEADER])
    return old_csrf


def _age_rotation(app, client):
    """Move the replayed cookie's revocation outside the reuse grace window (AT-326)."""
    from datetime import UTC, datetime

    jti = _refresh_jti(client, app)
    with app.app_context():
        row = TokenBlacklist.query.filter_by(jti=jti).one()
        row.revoked_at = datetime.now(UTC) - timedelta(hours=1)
        db.session.commit()


@pytest.fixture
def super_admin(app):
    with app.app_context():
        admin = SuperAdmin(username="cookieroot", email="cookieroot@example.com")
        admin.set_password("RootPass123!")
        db.session.add(admin)
        db.session.commit()
        admin_id = admin.id
    yield {"id": admin_id, "username": "cookieroot", "password": "RootPass123!"}
    with app.app_context():
        TokenBlacklist.query.delete()
        SuperAdmin.query.filter_by(id=admin_id).delete()
        db.session.commit()


def _login_super_admin(client, admin):
    return client.post("/api/auth/login", json={"username": admin["username"], "password": admin["password"]})


class TestCookieDelivery:
    """The refresh token is delivered as a hardened cookie, never in the body."""

    def test_login_sets_httponly_samesite_cookie_scoped_to_auth(self, app, client, test_user, test_organization):
        response = _login(client, test_organization)

        assert response.status_code == 200
        cookie = _refresh_set_cookie(response)
        assert "HttpOnly" in cookie
        assert "SameSite=Strict" in cookie
        assert "Path=/api/auth" in cookie
        assert f"Max-Age={int(app.config['JWT_REFRESH_TOKEN_EXPIRES'])}" in cookie

    def test_login_body_has_no_refresh_token(self, client, test_user, test_organization):
        data = _login(client, test_organization).get_json()

        assert "refresh_token" not in data
        assert data["access_token"]

    def test_login_sets_readable_csrf_cookie(self, client, test_user, test_organization):
        response = _login(client, test_organization)

        csrf = next(h for h in _set_cookie_headers(response) if h.startswith(f"{CSRF_COOKIE}="))
        assert "HttpOnly" not in csrf  # must be readable by JS for the double-submit header
        assert "SameSite=Strict" in csrf

    def test_register_delivers_cookie_not_body(self, client, db_session):
        response = client.post(
            "/api/auth/register",
            json={"username": "cookieuser", "email": "cookie@example.com", "password": "SecurePass123!"},
        )

        assert response.status_code == 201
        assert "refresh_token" not in response.get_json()
        assert client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH) is not None

    def test_secure_flag_follows_config(self, app, client, test_user, test_organization):
        app.config["JWT_COOKIE_SECURE"] = True
        try:
            response = _login(client, test_organization)
        finally:
            app.config["JWT_COOKIE_SECURE"] = False

        assert "Secure" in _refresh_set_cookie(response)


class TestRefresh:
    """POST /api/auth/refresh: cookie + CSRF header in, rotated cookie + access token out."""

    def test_refresh_returns_new_access_token_and_rotates_cookie(self, client, test_user, test_organization):
        _login(client, test_organization)
        old_cookie = client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value

        response = client.post("/api/auth/refresh", headers=_csrf_headers(client))

        assert response.status_code == 200
        assert response.get_json()["access_token"]
        assert "refresh_token" not in response.get_json()
        assert client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value != old_cookie

    def test_old_refresh_token_is_revoked_after_rotation(self, client, test_user, test_organization):
        _login(client, test_organization)
        old_cookie = client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value
        old_csrf = _csrf_headers(client)
        client.post("/api/auth/refresh", headers=old_csrf)

        # Replay the rotated-out token
        client.set_cookie(REFRESH_COOKIE, old_cookie, path="/api/auth")
        client.set_cookie(CSRF_COOKIE, old_csrf[CSRF_HEADER])
        replay = client.post("/api/auth/refresh", headers=old_csrf)

        assert replay.status_code == 401
        assert replay.get_json()["error_code"] == "auth.token_revoked"

    def test_missing_csrf_header_is_rejected(self, client, test_user, test_organization):
        _login(client, test_organization)

        response = client.post("/api/auth/refresh")

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.csrf_invalid"

    def test_wrong_csrf_header_is_rejected(self, client, test_user, test_organization):
        _login(client, test_organization)

        response = client.post("/api/auth/refresh", headers={CSRF_HEADER: "forged"})

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.csrf_invalid"

    def test_missing_cookie_is_rejected(self, client):
        response = client.post("/api/auth/refresh", headers={CSRF_HEADER: "x"})

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_missing"

    def test_refresh_token_in_authorization_header_is_not_accepted(self, client, test_user, test_organization):
        _login(client, test_organization)
        refresh = client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value
        client.delete_cookie(REFRESH_COOKIE, path="/api/auth")

        response = client.post("/api/auth/refresh", headers={"Authorization": f"Bearer {refresh}"})

        assert response.status_code == 401

    def test_access_token_cannot_be_used_as_refresh_cookie(self, client, test_user, test_organization):
        access = _login(client, test_organization).get_json()["access_token"]
        client.set_cookie(REFRESH_COOKIE, access, path="/api/auth")

        response = client.post("/api/auth/refresh", headers=_csrf_headers(client))

        assert response.status_code == 401

    def test_deactivated_user_cannot_refresh(self, client, app, test_user, test_organization):
        from app import db
        from app.features.membership.auth.domain.user_model import User

        _login(client, test_organization)
        with app.app_context():
            db.session.get(User, test_user["id"]).is_active = False
            db.session.commit()
        try:
            response = client.post("/api/auth/refresh", headers=_csrf_headers(client))
        finally:
            with app.app_context():
                db.session.get(User, test_user["id"]).is_active = True
                db.session.commit()

        assert response.status_code == 401


class TestRefreshHardening:
    """Reuse logging, race handling, mint-before-revoke and stale-cookie cleanup on /refresh."""

    def test_replay_of_rotated_token_logs_refresh_reuse(self, app, client, test_user, test_organization, caplog):
        old_csrf = _replay_setup(client, test_organization)
        _age_rotation(app, client)

        with caplog.at_level("WARNING"):
            client.post("/api/auth/refresh", headers=old_csrf)

        assert any(getattr(r, "event", None) == "jwt.refresh_reuse" for r in caplog.records)

    def test_revoked_access_token_does_not_log_refresh_reuse(self, client, test_user, test_organization, caplog):
        access = _login(client, test_organization).get_json()["access_token"]
        headers = {"Authorization": f"Bearer {access}"}
        client.post("/api/auth/logout", headers={**headers, **_csrf_headers(client)})

        with caplog.at_level("WARNING"):
            client.get("/api/auth/profile", headers=headers)

        assert not any(getattr(r, "event", None) == "jwt.refresh_reuse" for r in caplog.records)

    def test_replay_clears_stale_cookies(self, app, client, test_user, test_organization):
        old_csrf = _replay_setup(client, test_organization)
        _age_rotation(app, client)

        replay = client.post("/api/auth/refresh", headers=old_csrf)

        assert replay.status_code == 401
        assert _deletes_both_cookies(replay)

    def test_deactivated_user_refresh_clears_stale_cookies(self, client, app, test_user, test_organization):
        from app.features.membership.auth.domain.user_model import User

        _login(client, test_organization)
        with app.app_context():
            db.session.get(User, test_user["id"]).is_active = False
            db.session.commit()
        try:
            response = client.post("/api/auth/refresh", headers=_csrf_headers(client))
        finally:
            with app.app_context():
                db.session.get(User, test_user["id"]).is_active = True
                db.session.commit()

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.user_not_found_or_inactive"
        assert _deletes_both_cookies(response)

    def test_lost_race_returns_token_revoked(self, client, test_user, test_organization, monkeypatch):
        """Both parallel refreshes pass the blocklist check; the DB unique constraint decides the winner."""
        old_csrf = _replay_setup(client, test_organization)
        monkeypatch.setattr(TokenBlacklist, "is_revoked", staticmethod(lambda jti, family_id=None: False))

        replay = client.post("/api/auth/refresh", headers=old_csrf)

        assert replay.status_code == 401
        assert replay.get_json()["error_code"] == "auth.token_revoked"
        # The race winner just set a valid successor cookie; the loser must not delete it.
        assert not _set_cookie_headers(replay)

    def test_minting_failure_does_not_revoke_the_presented_token(self, app, client, test_user, test_organization):
        from unittest.mock import patch

        _login(client, test_organization)
        jti = _refresh_jti(client, app)
        csrf = _csrf_headers(client)

        with (
            patch.object(AuthService, "generate_tokens", side_effect=RuntimeError("signing failed")),
            pytest.raises(RuntimeError),
        ):
            client.post("/api/auth/refresh", headers=csrf)

        assert not _is_revoked(app, jti)
        assert client.post("/api/auth/refresh", headers=csrf).status_code == 200

    def test_rotation_refreshes_cookie_max_age(self, app, client, test_user, test_organization):
        _login(client, test_organization)

        response = client.post("/api/auth/refresh", headers=_csrf_headers(client))

        assert f"Max-Age={int(app.config['JWT_REFRESH_TOKEN_EXPIRES'])}" in _refresh_set_cookie(response)

    def test_super_admin_can_refresh_and_rotate(self, client, super_admin):
        _login_super_admin(client, super_admin)
        old_cookie = client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value

        response = client.post("/api/auth/refresh", headers=_csrf_headers(client))

        assert response.status_code == 200
        assert response.get_json()["access_token"]
        assert client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value != old_cookie


class TestLogoutHardening:
    """Logout always removes the cookies; CSRF and subject checks gate only the revocation."""

    def test_csrf_failure_clears_cookies_but_revokes_nothing(self, app, client, test_user, test_organization):
        _login(client, test_organization)
        jti = _refresh_jti(client, app)

        response = client.post("/api/auth/logout", headers={CSRF_HEADER: "forged"})

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.csrf_invalid"
        assert _deletes_both_cookies(response)
        assert not _is_revoked(app, jti)

    def test_valid_access_token_without_csrf_header_is_rejected(self, app, client, test_user, test_organization):
        access = _login(client, test_organization).get_json()["access_token"]
        jti = _refresh_jti(client, app)

        response = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {access}"})

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.csrf_invalid"
        assert _deletes_both_cookies(response)
        assert not _is_revoked(app, jti)

    def test_genuinely_expired_access_token_is_ignored(self, app, client, test_user, test_organization):
        _login(client, test_organization)
        jti = _refresh_jti(client, app)
        with app.app_context():
            expired = create_access_token(
                identity=str(test_user["id"]),
                additional_claims={"organization_id": str(test_organization["id"])},
                expires_delta=timedelta(seconds=-10),
            )

        response = client.post(
            "/api/auth/logout", headers={"Authorization": f"Bearer {expired}", **_csrf_headers(client)}
        )

        assert response.status_code == 200
        assert _is_revoked(app, jti)
        assert client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH) is None

    def test_subject_mismatch_does_not_revoke_the_cookies_token(
        self, app, client, test_user, test_organization, super_admin
    ):
        _login(client, test_organization)
        user_cookie = client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value
        user_csrf = _csrf_headers(client)
        user_jti = _refresh_jti(client, app)
        admin_access = _login_super_admin(client, super_admin).get_json()["access_token"]
        client.set_cookie(REFRESH_COOKIE, user_cookie, path="/api/auth")
        client.set_cookie(CSRF_COOKIE, user_csrf[CSRF_HEADER])

        response = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {admin_access}", **user_csrf})

        assert response.status_code == 200
        assert not _is_revoked(app, user_jti)
        assert client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH) is None

    def test_invalid_refresh_cookie_is_cleared_with_nothing_to_revoke(self, client, test_user, test_organization):
        access = _login(client, test_organization).get_json()["access_token"]
        csrf = _csrf_headers(client)
        client.set_cookie(REFRESH_COOKIE, "not-a-jwt", path="/api/auth")

        response = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {access}", **csrf})

        assert response.status_code == 200
        assert client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH) is None

    def test_expired_refresh_cookie_is_cleared_with_nothing_to_revoke(self, app, client, test_user, test_organization):
        from flask_jwt_extended import create_refresh_token

        access = _login(client, test_organization).get_json()["access_token"]
        with app.app_context():
            expired = create_refresh_token(identity=str(test_user["id"]), expires_delta=timedelta(seconds=-10))
            csrf = {CSRF_HEADER: decode_token(expired, allow_expired=True)["csrf"]}
        client.set_cookie(REFRESH_COOKIE, expired, path="/api/auth")

        response = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {access}", **csrf})

        assert response.status_code == 200
        assert client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH) is None

    def test_super_admin_logout_revokes_refresh_token(self, app, client, super_admin):
        access = _login_super_admin(client, super_admin).get_json()["access_token"]
        cookie = client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value
        csrf = _csrf_headers(client)
        jti = _refresh_jti(client, app)

        response = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {access}", **csrf})

        assert response.status_code == 200
        assert _is_revoked(app, jti)
        client.set_cookie(REFRESH_COOKIE, cookie, path="/api/auth")
        client.set_cookie(CSRF_COOKIE, csrf[CSRF_HEADER])
        assert client.post("/api/auth/refresh", headers=csrf).get_json()["error_code"] == "auth.token_revoked"

    def test_super_admin_logout_via_cookie_only(self, app, client, super_admin):
        _login_super_admin(client, super_admin)
        jti = _refresh_jti(client, app)

        response = client.post("/api/auth/logout", headers=_csrf_headers(client))

        assert response.status_code == 200
        assert _is_revoked(app, jti)


class TestLogout:
    """POST /api/auth/logout deletes the cookie and revokes the refresh token server-side."""

    def test_logout_with_access_token_and_cookie_clears_cookie(self, client, test_user, test_organization):
        access = _login(client, test_organization).get_json()["access_token"]

        response = client.post(
            "/api/auth/logout",
            headers={"Authorization": f"Bearer {access}", **_csrf_headers(client)},
        )

        assert response.status_code == 200
        deleted = _refresh_set_cookie(response)
        assert "Expires=Thu, 01 Jan 1970" in deleted or "Max-Age=0" in deleted
        assert client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH) is None

    def test_logout_revokes_refresh_token(self, client, test_user, test_organization):
        access = _login(client, test_organization).get_json()["access_token"]
        cookie = client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH).value
        csrf = _csrf_headers(client)
        client.post("/api/auth/logout", headers={"Authorization": f"Bearer {access}", **csrf})

        client.set_cookie(REFRESH_COOKIE, cookie, path="/api/auth")
        client.set_cookie(CSRF_COOKIE, csrf[CSRF_HEADER])
        replay = client.post("/api/auth/refresh", headers=csrf)

        assert replay.status_code == 401
        assert replay.get_json()["error_code"] == "auth.token_revoked"

    def test_logout_works_with_expired_access_token_via_cookie_only(self, client, test_user, test_organization):
        _login(client, test_organization)

        response = client.post("/api/auth/logout", headers=_csrf_headers(client))

        assert response.status_code == 200
        assert client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH) is None

    def test_logout_with_cookie_requires_csrf_header(self, client, test_user, test_organization):
        _login(client, test_organization)

        response = client.post("/api/auth/logout")

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.csrf_invalid"
        assert client.get_cookie(REFRESH_COOKIE, path=AUTH_PATH) is None

    def test_logout_with_wrong_csrf_header_is_rejected(self, client, test_user, test_organization):
        _login(client, test_organization)

        response = client.post("/api/auth/logout", headers={CSRF_HEADER: "forged"})

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.csrf_invalid"

    def test_logout_without_any_credentials_is_401(self, client):
        response = client.post("/api/auth/logout")

        assert response.status_code == 401

    def test_logout_still_revokes_access_token(self, client, test_user, test_organization):
        access = _login(client, test_organization).get_json()["access_token"]
        headers = {"Authorization": f"Bearer {access}"}
        client.post("/api/auth/logout", headers={**headers, **_csrf_headers(client)})

        assert client.get("/api/auth/profile", headers=headers).status_code == 401


class TestCustomerPortalUnaffected:
    """The customer portal has its own cookie session (#996) and never touches the admin cookies."""

    def test_customer_register_sets_no_admin_cookie_and_no_body_refresh_token(self, client):
        response = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "buyer-cookie@example.com", "password": "SecurePass123!"},
        )

        data = response.get_json()
        assert data["access_token"]
        assert "refresh_token" not in data
        cookie_names = [c.split("=", 1)[0] for c in response.headers.getlist("Set-Cookie")]
        assert "refresh_token_cookie" not in cookie_names
        assert "csrf_refresh_token" not in cookie_names
        assert "customer_refresh_token" in cookie_names

    def test_customer_tokens_keep_their_own_lifetimes(self, app, client):
        data = client.post(
            "/api/public/customer-portal/account/register",
            json={"email": "buyer-life@example.com", "password": "SecurePass123!"},
        ).get_json()

        refresh_cookie = client.get_cookie(
            "customer_refresh_token", path="/api/public/customer-portal/account/session"
        )
        with app.app_context():
            access = decode_token(data["access_token"])
            refresh = decode_token(refresh_cookie.value)
        assert refresh["exp"] - refresh["iat"] == int(timedelta(days=30).total_seconds())
        assert access["exp"] - access["iat"] == int(timedelta(hours=1).total_seconds())


@pytest.mark.parametrize("path", ["/api/auth/login", "/api/auth/register"])
def test_no_refresh_token_key_in_error_free_bodies(client, path):
    response = client.post(path, json={})
    assert "refresh_token" not in (response.get_json() or {})


class TestCrossOriginSetup:
    """Dev runs SPA (:5173) and API (:5000) on different origins, so credentialed CORS must allow the CSRF header."""

    ORIGIN = "http://localhost:5173"

    def test_preflight_allows_credentials_and_csrf_header(self, app, client):
        response = client.options(
            "/api/auth/refresh",
            headers={
                "Origin": self.ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "x-csrf-token,authorization",
            },
        )

        if self.ORIGIN not in app.config["CORS_ORIGINS"]:
            pytest.skip("test environment CORS_ORIGINS does not include the dev SPA origin")
        assert response.headers["Access-Control-Allow-Credentials"] == "true"
        assert "x-csrf-token" in response.headers["Access-Control-Allow-Headers"].lower()
        assert response.headers["Access-Control-Allow-Origin"] == self.ORIGIN

    def test_cookie_has_no_domain_attribute_so_it_follows_the_proxy_host(self, client, test_user, test_organization):
        """Host-only cookie: works behind Caddy/Vite proxy (same host) and across ports in dev."""
        response = _login(client, test_organization)

        assert "Domain=" not in _refresh_set_cookie(response)
