"""Tests for the customer-portal cookie session (#996, PR 2).

Login/register deliver the refresh token only as the HttpOnly cookie
``customer_refresh_token`` (path ``/api/public/customer-portal/account/session``)
plus the JS-readable ``customer_csrf_refresh_token`` cookie. ``POST
.../session/refresh`` rotates it (family, reuse detection, absolute session
cap), ``POST .../session/logout`` ends the session family. The admin app's
cookies (``refresh_token_cookie``/``csrf_refresh_token``) are never touched.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from flask_jwt_extended import create_access_token, create_refresh_token, decode_token

from app import db, limiter
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.token_issuance import principal_claims
from app.features.membership.customer_account.domain.models import CustomerAccount

BASE = "/api/public/customer-portal/account"
SESSION_PATH = f"{BASE}/session"
REFRESH_COOKIE = "customer_refresh_token"
CSRF_COOKIE = "customer_csrf_refresh_token"
ADMIN_REFRESH_COOKIE = "refresh_token_cookie"
ADMIN_CSRF_COOKIE = "csrf_refresh_token"
PASSWORD = "SecurePass123!"


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Register/login are limited to 10/min; the session-scoped app keeps the counters."""
    limiter.storage.reset()
    yield
    limiter.storage.reset()


def _register(client, email="session@example.com"):
    return client.post(f"{BASE}/register", json={"email": email, "password": PASSWORD})


def _cookies(client):
    refresh = client.get_cookie(REFRESH_COOKIE, path=SESSION_PATH)
    csrf = client.get_cookie(CSRF_COOKIE, path="/")
    return (refresh.value if refresh else None, csrf.value if csrf else None)


def _put_cookies(client, refresh, csrf):
    client.set_cookie(REFRESH_COOKIE, refresh, path=SESSION_PATH)
    client.set_cookie(CSRF_COOKIE, csrf, path="/")


def _refresh(client, csrf=None):
    header = csrf if csrf is not None else _cookies(client)[1]
    return client.post(f"{SESSION_PATH}/refresh", headers={"X-CSRF-TOKEN": header})


def _claims(app, token):
    with app.app_context():
        return decode_token(token, allow_expired=True)


def _set_cookie_headers(response, name):
    return [c for c in response.headers.getlist("Set-Cookie") if c.startswith(f"{name}=")]


def _clears(response, name):
    """True if the response deletes cookie ``name`` (empty value, expired)."""
    return any(c.startswith(f"{name}=;") and "Max-Age=0" in c for c in _set_cookie_headers(response, name))


def _account(app, email):
    with app.app_context():
        return CustomerAccount.query.filter_by(email=email).one()


def _mint_refresh(app, email, **overrides):
    """Mint a customer refresh token with the real claims, optionally overriding/removing some."""
    with app.app_context():
        account = CustomerAccount.query.filter_by(email=email).one()
        claims = principal_claims(account)
        claims.update({"fid": str(uuid.uuid4()), "auth_time": int(datetime.now(UTC).timestamp())})
        expires = overrides.pop("expires_delta", timedelta(days=30))
        for key, value in overrides.items():
            if value is None:
                claims.pop(key, None)
            else:
                claims[key] = value
        return create_refresh_token(identity=str(account.id), additional_claims=claims, expires_delta=expires)


def _csrf_of(app, token):
    return _claims(app, token)["csrf"]


def _age_revocation(app, jti, seconds=60):
    """Pretend the token was rotated out ``seconds`` ago (outside the grace window)."""
    with app.app_context():
        row = TokenBlacklist.query.filter_by(jti=jti).one()
        row.revoked_at = datetime.now(UTC) - timedelta(seconds=seconds)
        db.session.commit()


def _family_revoked(app, fid):
    with app.app_context():
        return TokenBlacklist.query.filter_by(jti=fid, token_type="family").first() is not None


class TestLoginAndRegisterSetCookies:
    """Login and register deliver the refresh token only as cookies (E1)."""

    def test_register_sets_cookies_and_omits_refresh_token_from_body(self, client):
        response = _register(client)

        assert response.status_code == 201
        body = response.get_json()
        assert "refresh_token" not in body
        assert body["access_token"]
        assert body["account"]["email"] == "session@example.com"
        refresh_header = _set_cookie_headers(response, REFRESH_COOKIE)[0]
        assert f"Path={SESSION_PATH}" in refresh_header
        assert "HttpOnly" in refresh_header
        assert "SameSite=Strict" in refresh_header
        assert f"Max-Age={30 * 24 * 3600}" in refresh_header
        assert "Domain=" not in refresh_header
        csrf_header = _set_cookie_headers(response, CSRF_COOKIE)[0]
        assert "Path=/;" in csrf_header or csrf_header.endswith("Path=/")
        assert "HttpOnly" not in csrf_header
        assert "SameSite=Strict" in csrf_header

    def test_login_sets_cookies_and_omits_refresh_token_from_body(self, client):
        _register(client, "login-cookie@example.com")
        fresh = client.application.test_client()

        response = fresh.post(f"{BASE}/login", json={"email": "login-cookie@example.com", "password": PASSWORD})

        assert response.status_code == 200
        assert "refresh_token" not in response.get_json()
        refresh, csrf = _cookies(fresh)
        assert refresh and csrf

    def test_csrf_cookie_matches_the_refresh_tokens_csrf_claim(self, client, app):
        _register(client)
        refresh, csrf = _cookies(client)

        assert _csrf_of(app, refresh) == csrf

    def test_tokens_carry_one_family_and_auth_time(self, client, app):
        response = _register(client)
        access = _claims(app, response.get_json()["access_token"])
        refresh = _claims(app, _cookies(client)[0])

        assert access["fid"] and access["fid"] == refresh["fid"]
        assert access["auth_time"] == refresh["auth_time"]
        assert abs(access["auth_time"] - datetime.now(UTC).timestamp()) < 60

    def test_access_token_lifetime_stays_one_hour_until_the_pwa_refreshes(self, client, app):
        access = _claims(app, _register(client).get_json()["access_token"])

        assert access["exp"] - access["iat"] == 3600

    def test_secure_flag_follows_jwt_cookie_secure(self, client, app):
        app.config["JWT_COOKIE_SECURE"] = True
        try:
            response = _register(client, "secure@example.com")
        finally:
            app.config["JWT_COOKIE_SECURE"] = False

        assert "Secure" in _set_cookie_headers(response, REFRESH_COOKIE)[0]
        assert "Secure" in _set_cookie_headers(response, CSRF_COOKIE)[0]

    def test_admin_cookies_are_not_touched(self, client):
        response = _register(client)

        assert not _set_cookie_headers(response, ADMIN_REFRESH_COOKIE)
        assert not _set_cookie_headers(response, ADMIN_CSRF_COOKIE)


class TestSessionRefresh:
    """POST .../session/refresh: cookie + CSRF, rotation, rejection rules."""

    def test_valid_refresh_rotates_and_returns_access_token_and_account(self, client, app):
        _register(client)
        old_refresh, _ = _cookies(client)

        response = _refresh(client)

        assert response.status_code == 200
        body = response.get_json()
        assert body["account"]["email"] == "session@example.com"
        assert "refresh_token" not in body
        new_refresh, new_csrf = _cookies(client)
        old, new = _claims(app, old_refresh), _claims(app, new_refresh)
        assert new["jti"] != old["jti"]
        assert (new["fid"], new["auth_time"]) == (old["fid"], old["auth_time"])
        assert _claims(app, body["access_token"])["fid"] == old["fid"]
        assert new_csrf == new["csrf"]
        with app.app_context():
            row = TokenBlacklist.query.filter_by(jti=old["jti"]).one()
            assert row.customer_account_id == uuid.UUID(old["sub"])

    def test_new_access_token_works_on_account_routes(self, client):
        _register(client)
        access = _refresh(client).get_json()["access_token"]

        response = client.get(f"{BASE}/organizations", headers={"Authorization": f"Bearer {access}"})

        assert response.status_code == 200

    def test_missing_cookie_is_token_missing(self, client):
        response = client.post(f"{SESSION_PATH}/refresh", headers={"X-CSRF-TOKEN": "x"})

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_missing"

    @pytest.mark.parametrize("headers", [{}, {"X-CSRF-TOKEN": ""}, {"X-CSRF-TOKEN": "wrong"}])
    def test_missing_empty_or_wrong_csrf_is_rejected_without_revoking(self, client, app, headers):
        _register(client)
        refresh, _ = _cookies(client)

        response = client.post(f"{SESSION_PATH}/refresh", headers=headers)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.csrf_invalid"
        assert not _set_cookie_headers(response, REFRESH_COOKIE)
        with app.app_context():
            assert not TokenBlacklist.is_jti_blacklisted(_claims(app, refresh)["jti"])
        assert _refresh(client).status_code == 200

    def test_csrf_of_another_session_is_rejected(self, client, app):
        _register(client)
        other = _mint_refresh(app, "session@example.com")

        response = _refresh(client, csrf=_csrf_of(app, other))

        assert response.get_json()["error_code"] == "auth.csrf_invalid"

    def test_admin_csrf_cookie_name_is_not_accepted_as_customer_csrf(self, client):
        _register(client)
        refresh, csrf = _cookies(client)
        client.delete_cookie(CSRF_COOKIE, path="/")
        client.set_cookie(ADMIN_CSRF_COOKIE, csrf, path="/")

        response = client.post(f"{SESSION_PATH}/refresh")

        assert response.get_json()["error_code"] == "auth.csrf_invalid"

    def test_refresh_token_without_family_is_rejected(self, client, app):
        """Pre-PR-2 customer refresh tokens (no ``fid``) can never be replayed via the cookie."""
        _register(client)
        legacy = _mint_refresh(app, "session@example.com", fid=None)
        _put_cookies(client, legacy, _csrf_of(app, legacy))

        response = _refresh(client)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_invalid"

    def test_customer_access_token_in_refresh_cookie_is_rejected(self, client, app):
        access = _register(client).get_json()["access_token"]
        _put_cookies(client, access, _csrf_of(app, access))

        response = _refresh(client)

        assert response.get_json()["error_code"] == "auth.token_invalid"

    def test_expired_refresh_token_is_token_expired(self, client, app):
        _register(client)
        expired = _mint_refresh(app, "session@example.com", expires_delta=timedelta(seconds=-60))
        _put_cookies(client, expired, _csrf_of(app, expired))

        response = _refresh(client)

        assert response.get_json()["error_code"] == "auth.token_expired"

    def test_tampered_refresh_token_is_token_invalid(self, client, app):
        _register(client)
        refresh, csrf = _cookies(client)
        header, payload, signature = refresh.split(".")
        _put_cookies(client, f"{header}.{payload}.{signature[::-1]}", csrf)

        response = _refresh(client)

        assert response.get_json()["error_code"] == "auth.token_invalid"

    def test_refresh_cookie_is_not_a_credential_for_account_routes(self, client):
        _register(client)
        refresh, _ = _cookies(client)
        client.set_cookie(REFRESH_COOKIE, refresh, path="/")

        response = client.get(f"{BASE}/organizations")

        assert response.status_code == 401


class TestRefreshReuseAndRevocation:
    """Reuse detection, family revocation, principal checks, absolute session cap."""

    def test_reuse_within_grace_window_keeps_session_and_cookies(self, client, app):
        _register(client)
        old_refresh, old_csrf = _cookies(client)
        _refresh(client)
        successor = _cookies(client)
        _put_cookies(client, old_refresh, old_csrf)

        replay = _refresh(client)

        assert replay.status_code == 401
        assert replay.get_json()["error_code"] == "auth.token_revoked"
        assert not _set_cookie_headers(replay, REFRESH_COOKIE)
        assert not _family_revoked(app, _claims(app, old_refresh)["fid"])
        _put_cookies(client, *successor)
        assert _refresh(client).status_code == 200

    def test_reuse_after_grace_window_revokes_family_and_clears_cookies(self, client, app):
        _register(client)
        old_refresh, old_csrf = _cookies(client)
        successor_access = _refresh(client).get_json()["access_token"]
        successor = _cookies(client)
        old = _claims(app, old_refresh)
        _age_revocation(app, old["jti"])
        _put_cookies(client, old_refresh, old_csrf)

        replay = _refresh(client)

        assert replay.get_json()["error_code"] == "auth.token_revoked"
        assert _clears(replay, REFRESH_COOKIE) and _clears(replay, CSRF_COOKIE)
        assert _family_revoked(app, old["fid"])
        _put_cookies(client, *successor)
        assert _refresh(client).get_json()["error_code"] == "auth.token_revoked"
        account_route = client.get(f"{BASE}/organizations", headers={"Authorization": f"Bearer {successor_access}"})
        assert account_route.status_code == 401

    def test_family_marker_outlives_the_customer_refresh_token(self, client, app):
        _register(client)
        old_refresh, old_csrf = _cookies(client)
        _refresh(client)
        old = _claims(app, old_refresh)
        _age_revocation(app, old["jti"])
        _put_cookies(client, old_refresh, old_csrf)
        _refresh(client)

        with app.app_context():
            marker = TokenBlacklist.query.filter_by(jti=old["fid"], token_type="family").one()
            expires_at = marker.expires_at if marker.expires_at.tzinfo else marker.expires_at.replace(tzinfo=UTC)
            assert expires_at - datetime.now(UTC) > timedelta(days=29)

    def test_token_version_bump_rejects_and_clears_cookies(self, client, app):
        _register(client)
        with app.app_context():
            account = CustomerAccount.query.filter_by(email="session@example.com").one()
            account.token_version = (account.token_version or 0) + 1
            db.session.commit()

        response = _refresh(client)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_revoked"
        assert _clears(response, REFRESH_COOKIE)

    def test_deleted_account_rejects_and_clears_cookies(self, client, app):
        _register(client)
        with app.app_context():
            db.session.delete(CustomerAccount.query.filter_by(email="session@example.com").one())
            db.session.commit()

        response = _refresh(client)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.user_not_found_or_inactive"
        assert _clears(response, REFRESH_COOKIE)

    def test_rotation_carries_auth_time_so_the_absolute_cap_still_applies(self, client, app):
        """Just inside the cap a refresh rotates; the successor keeps ``auth_time`` (not its own ``iat``)."""
        _register(client)
        cap = app.config["CUSTOMER_SESSION_MAX_AGE"]
        auth_time = int(datetime.now(UTC).timestamp() - cap.total_seconds()) + 5
        token = _mint_refresh(app, "session@example.com", auth_time=auth_time)
        _put_cookies(client, token, _csrf_of(app, token))

        rotated = _refresh(client)

        assert rotated.status_code == 200
        successor = _claims(app, _cookies(client)[0])
        assert successor["auth_time"] == auth_time
        app.config["CUSTOMER_SESSION_MAX_AGE"] = cap - timedelta(seconds=10)
        try:
            expired = _refresh(client)
        finally:
            app.config["CUSTOMER_SESSION_MAX_AGE"] = cap
        assert expired.get_json()["error_code"] == "auth.session_expired"
        assert _clears(expired, REFRESH_COOKIE)

    def test_session_at_the_cap_is_expired(self, client, app):
        _register(client)
        cap = app.config["CUSTOMER_SESSION_MAX_AGE"]
        auth_time = int(datetime.now(UTC).timestamp() - cap.total_seconds())
        token = _mint_refresh(app, "session@example.com", auth_time=auth_time)
        _put_cookies(client, token, _csrf_of(app, token))

        response = _refresh(client)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.session_expired"
        with app.app_context():
            assert TokenBlacklist.is_jti_blacklisted(_claims(app, token)["jti"])


class TestAdminAndCustomerIsolation:
    """Admin and customer sessions on one origin never cross over."""

    def _admin_login(self, client, org):
        return client.post(
            "/api/auth/login",
            json={"username": "testuser", "password": "TestPass123!", "org_slug": org["slug"]},
        )

    def test_admin_refresh_token_in_customer_cookie_is_rejected_without_touching_its_family(
        self, client, app, test_user, test_organization
    ):
        self._admin_login(client, test_organization)
        admin_refresh = client.get_cookie(ADMIN_REFRESH_COOKIE, path="/api/auth").value
        admin_csrf = client.get_cookie(ADMIN_CSRF_COOKIE, path="/").value
        client.post("/api/auth/refresh", headers={"X-CSRF-TOKEN": admin_csrf})
        admin_successor_csrf = client.get_cookie(ADMIN_CSRF_COOKIE, path="/").value
        old = _claims(app, admin_refresh)
        _age_revocation(app, old["jti"])
        _put_cookies(client, admin_refresh, admin_csrf)

        response = _refresh(client)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_invalid"
        assert not _family_revoked(app, old["fid"])
        admin = client.post("/api/auth/refresh", headers={"X-CSRF-TOKEN": admin_successor_csrf})
        assert admin.status_code == 200

    def test_customer_refresh_token_in_admin_cookie_is_rejected(self, client, app):
        _register(client)
        refresh, csrf = _cookies(client)
        client.set_cookie(ADMIN_REFRESH_COOKIE, refresh, path="/api/auth")
        client.set_cookie(ADMIN_CSRF_COOKIE, csrf, path="/")

        response = client.post("/api/auth/refresh", headers={"X-CSRF-TOKEN": csrf})

        assert response.status_code == 401
        with app.app_context():
            assert not TokenBlacklist.is_jti_blacklisted(_claims(app, refresh)["jti"])

    def test_admin_and_customer_sessions_coexist_in_one_browser(self, client, test_user, test_organization):
        self._admin_login(client, test_organization)
        _register(client)

        admin_csrf = client.get_cookie(ADMIN_CSRF_COOKIE, path="/").value
        admin = client.post("/api/auth/refresh", headers={"X-CSRF-TOKEN": admin_csrf})
        customer = _refresh(client)

        assert admin.status_code == 200
        assert customer.status_code == 200
        assert not _set_cookie_headers(customer, ADMIN_REFRESH_COOKIE)
        assert not _set_cookie_headers(admin, REFRESH_COOKIE)


class TestSessionLogout:
    """POST .../session/logout: cookie + CSRF and/or Bearer, family revoked, cookies deleted."""

    def _logout(self, client, csrf=None, bearer=None):
        headers = {}
        if csrf is not None:
            headers["X-CSRF-TOKEN"] = csrf
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        return client.post(f"{SESSION_PATH}/logout", headers=headers)

    def test_cookie_logout_revokes_family_and_clears_cookies(self, client, app):
        access = _register(client).get_json()["access_token"]
        refresh, csrf = _cookies(client)

        response = self._logout(client, csrf=csrf)

        assert response.status_code == 200
        assert _clears(response, REFRESH_COOKIE) and _clears(response, CSRF_COOKIE)
        assert _family_revoked(app, _claims(app, refresh)["fid"])
        assert client.get(f"{BASE}/organizations", headers={"Authorization": f"Bearer {access}"}).status_code == 401
        _put_cookies(client, refresh, csrf)
        assert _refresh(client).get_json()["error_code"] == "auth.token_revoked"

    def test_bearer_only_logout_revokes_the_family(self, client, app):
        access = _register(client).get_json()["access_token"]
        refresh, csrf = _cookies(client)
        client.delete_cookie(REFRESH_COOKIE, path=SESSION_PATH)

        response = self._logout(client, bearer=access)

        assert response.status_code == 200
        assert _family_revoked(app, _claims(app, access)["fid"])
        with app.app_context():
            row = TokenBlacklist.query.filter_by(jti=_claims(app, access)["jti"]).one()
            assert row.customer_account_id is not None

    @pytest.mark.parametrize("csrf", [None, "", "wrong"])
    def test_cookie_without_valid_csrf_revokes_nothing_and_keeps_cookies(self, client, app, csrf):
        """A cross-site POST can neither log the user out nor delete the cookies (also with SameSite=None)."""
        _register(client)
        refresh, good_csrf = _cookies(client)

        response = self._logout(client, csrf=csrf)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.csrf_invalid"
        assert not _set_cookie_headers(response, REFRESH_COOKIE)
        assert not _set_cookie_headers(response, CSRF_COOKIE)
        assert not _family_revoked(app, _claims(app, refresh)["fid"])
        assert _refresh(client).status_code == 200

    def test_valid_bearer_is_revoked_even_when_cookie_csrf_fails(self, client, app):
        access = _register(client).get_json()["access_token"]
        refresh, _ = _cookies(client)

        response = self._logout(client, csrf="wrong", bearer=access)

        assert response.get_json()["error_code"] == "auth.csrf_invalid"
        assert _family_revoked(app, _claims(app, access)["fid"])
        with app.app_context():
            assert TokenBlacklist.is_jti_blacklisted(_claims(app, access)["jti"])
            assert not TokenBlacklist.is_jti_blacklisted(_claims(app, refresh)["jti"])
        assert _refresh(client).get_json()["error_code"] == "auth.token_revoked"

    def test_bearer_of_other_account_with_bad_csrf_leaves_cookie_session_alive(self, client, app):
        _register(client, "victim2@example.com")
        victim_refresh, _ = _cookies(client)
        attacker_access = _register(app.test_client(), "other2@example.com").get_json()["access_token"]

        self._logout(client, csrf="wrong", bearer=attacker_access)

        assert not _family_revoked(app, _claims(app, victim_refresh)["fid"])
        assert _refresh(client).status_code == 200

    def test_no_credentials_is_token_missing(self, client):
        response = self._logout(client)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_missing"

    def test_expired_cookie_logout_succeeds_and_clears(self, client, app):
        _register(client)
        expired = _mint_refresh(app, "session@example.com", expires_delta=timedelta(seconds=-60))
        _put_cookies(client, expired, _csrf_of(app, expired))

        response = self._logout(client, csrf=_csrf_of(app, expired))

        assert response.status_code == 200
        assert _clears(response, REFRESH_COOKIE)

    def test_bearer_and_cookie_of_different_accounts_revoke_only_the_bearer(self, client, app):
        _register(client, "victim@example.com")
        victim_refresh, victim_csrf = _cookies(client)
        other = app.test_client()
        attacker_access = _register(other, "other@example.com").get_json()["access_token"]

        response = self._logout(client, csrf=victim_csrf, bearer=attacker_access)

        assert response.status_code == 200
        assert not _family_revoked(app, _claims(app, victim_refresh)["fid"])
        assert _family_revoked(app, _claims(app, attacker_access)["fid"])

    def test_admin_bearer_is_ignored_by_customer_logout(self, client, app, test_user, test_organization):
        login = client.post(
            "/api/auth/login",
            json={"username": "testuser", "password": "TestPass123!", "org_slug": test_organization["slug"]},
        )
        admin_access = login.get_json()["access_token"]

        response = self._logout(client, bearer=admin_access)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_missing"
        with app.app_context():
            assert not TokenBlacklist.is_jti_blacklisted(_claims(app, admin_access)["jti"])

    def test_admin_refresh_cookie_value_in_customer_cookie_is_not_revoked(
        self, client, app, test_user, test_organization
    ):
        with app.app_context():
            admin_refresh = create_refresh_token(identity="1", additional_claims={"username": "root", "fid": str(uuid.uuid4())})
        _put_cookies(client, admin_refresh, _csrf_of(app, admin_refresh))

        response = self._logout(client, csrf=_csrf_of(app, admin_refresh))

        assert response.status_code == 200
        with app.app_context():
            assert not TokenBlacklist.is_jti_blacklisted(_claims(app, admin_refresh)["jti"])
        assert not _family_revoked(app, _claims(app, admin_refresh)["fid"])


class TestLegacyLogoutAndDeletion:
    """The old bearer ``/logout`` (kept until PR 4) and account deletion end the cookie session too."""

    def test_legacy_logout_revokes_the_family_and_clears_cookies(self, client, app):
        access = _register(client).get_json()["access_token"]
        refresh, csrf = _cookies(client)

        response = client.post(f"{BASE}/logout", headers={"Authorization": f"Bearer {access}"})

        assert response.status_code == 200
        assert _clears(response, REFRESH_COOKIE) and _clears(response, CSRF_COOKIE)
        _put_cookies(client, refresh, csrf)
        assert _refresh(client).get_json()["error_code"] == "auth.token_revoked"

    def test_legacy_logout_ignores_a_body_refresh_token_of_another_account(self, client, app):
        _register(client, "first@example.com")
        foreign = _mint_refresh(app, "first@example.com")
        other = app.test_client()
        other_access = _register(other, "second@example.com").get_json()["access_token"]

        response = other.post(
            f"{BASE}/logout",
            headers={"Authorization": f"Bearer {other_access}"},
            json={"refresh_token": foreign},
        )

        assert response.status_code == 200
        with app.app_context():
            assert not TokenBlacklist.is_jti_blacklisted(_claims(app, foreign)["jti"])
        assert not _family_revoked(app, _claims(app, foreign)["fid"])

    def test_account_deletion_clears_the_cookies(self, client):
        access = _register(client).get_json()["access_token"]

        response = client.delete(f"{BASE}/account", headers={"Authorization": f"Bearer {access}"})

        assert response.status_code == 204
        assert _clears(response, REFRESH_COOKIE) and _clears(response, CSRF_COOKIE)

    def test_access_token_minted_without_family_still_works(self, client, app):
        """Old 1-h access tokens (no ``fid``) from before the deploy stay valid until they expire."""
        _register(client)
        account = _account(app, "session@example.com")
        with app.app_context():
            legacy = create_access_token(identity=str(account.id), additional_claims=principal_claims(account))

        response = client.get(f"{BASE}/organizations", headers={"Authorization": f"Bearer {legacy}"})

        assert response.status_code == 200


class TestCsrfClaimAndRaces:
    """The customer ``csrf`` claim is explicit; logout/refresh races stay closed (#1061 review)."""

    def test_customer_refresh_token_has_csrf_even_without_global_csrf_protect(self, client, app):
        app.config["JWT_COOKIE_CSRF_PROTECT"] = False
        try:
            _register(client)
        finally:
            app.config["JWT_COOKIE_CSRF_PROTECT"] = True
        refresh, csrf = _cookies(client)

        assert csrf and _claims(app, refresh)["csrf"] == csrf
        assert _refresh(client).status_code == 200

    def test_refresh_token_without_csrf_claim_is_rejected(self, client, app):
        _register(client)
        app.config["JWT_COOKIE_CSRF_PROTECT"] = False
        try:
            token = _mint_refresh(app, "session@example.com", csrf=None)
        finally:
            app.config["JWT_COOKIE_CSRF_PROTECT"] = True
        assert "csrf" not in _claims(app, token)
        _put_cookies(client, token, "anything")

        response = _refresh(client)

        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_invalid"
        assert "access_token" not in response.get_json()

    def test_replay_after_logout_inside_grace_window_issues_nothing(self, client, app):
        _register(client)
        refresh, csrf = _cookies(client)
        assert client.post(f"{SESSION_PATH}/logout", headers={"X-CSRF-TOKEN": csrf}).status_code == 200
        _put_cookies(client, refresh, csrf)

        replay = _refresh(client)

        assert replay.status_code == 401
        assert replay.get_json()["error_code"] == "auth.token_revoked"
        assert "access_token" not in replay.get_json()
        assert not _set_cookie_headers(replay, REFRESH_COOKIE)
        assert not _set_cookie_headers(replay, CSRF_COOKIE)

    def test_access_token_minted_by_a_refresh_racing_logout_is_rejected(self, client, app):
        """A refresh that wins against a concurrent logout still mints into the revoked family."""
        old_access = _register(client).get_json()["access_token"]
        new_access = _refresh(client).get_json()["access_token"]

        client.post(f"{SESSION_PATH}/logout", headers={"Authorization": f"Bearer {old_access}"})

        response = client.get(f"{BASE}/organizations", headers={"Authorization": f"Bearer {new_access}"})
        assert response.status_code == 401
        assert response.get_json()["error_code"] == "auth.token_revoked"

    def test_parallel_refresh_with_same_cookie_has_one_winner(self, client, app, monkeypatch):
        """Both requests pass the blocklist check (simulated); the unique jti decides, the loser keeps cookies.

        Real threads are not used: the session-scoped app and Flask-SQLAlchemy's scoped
        session make concurrent test-client requests nondeterministic in this suite.
        """
        _register(client)
        refresh, csrf = _cookies(client)
        assert _refresh(client).status_code == 200
        _put_cookies(client, refresh, csrf)
        monkeypatch.setattr(TokenBlacklist, "is_revoked", staticmethod(lambda jti, family_id=None: False))

        loser = _refresh(client)

        assert loser.status_code == 401
        assert loser.get_json()["error_code"] == "auth.token_revoked"
        assert "access_token" not in loser.get_json()
        assert not _set_cookie_headers(loser, REFRESH_COOKIE)


class TestSessionRateLimit:
    """/session/refresh and /session/logout are limited per IP (30/min)."""

    @pytest.mark.parametrize("path", ["refresh", "logout"])
    def test_31st_request_in_a_minute_is_limited(self, client, path):
        statuses = [client.post(f"{SESSION_PATH}/{path}").status_code for _ in range(31)]

        assert statuses[:30] == [401] * 30
        assert statuses[30] == 429
