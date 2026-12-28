"""JWT failures must answer 401 + ``error_code`` even when exceptions do not propagate (production, AT-332).

The shared ``app`` fixture runs with ``TESTING=True``, which makes Flask propagate
exceptions out of Flask-RESTX and hides the production code path (gunicorn, no debug).
These tests pin ``PROPAGATE_EXCEPTIONS=False`` to mirror production.
"""

from datetime import UTC, datetime, timedelta

import pytest
from flask_jwt_extended import create_access_token, create_refresh_token, decode_token

from app import db
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist

PROTECTED = ["/api/auth/profile", "/api/auth/users"]


@pytest.fixture
def prod_client(app):
    """Test client with exception propagation off, as under gunicorn without debug."""
    app.config["PROPAGATE_EXCEPTIONS"] = False
    try:
        yield app.test_client()
    finally:
        app.config["PROPAGATE_EXCEPTIONS"] = None


def _token(app, user, **kwargs):
    with app.app_context():
        return create_access_token(
            identity=str(user["id"]),
            additional_claims={
                "username": user["username"],
                "role": user["role"],
                "organization_id": str(user["organization_id"]),
            },
            **kwargs,
        )


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _assert_401(response, error_code):
    assert response.status_code == 401, response.get_data(as_text=True)
    body = response.get_json()
    assert body["error_code"] == error_code
    assert body["status"] == 401


@pytest.mark.parametrize("path", PROTECTED)
class TestProtectedEndpointsWithoutPropagation:
    """Every JWT failure mode on @jwt_required endpoints."""

    def test_missing_token(self, prod_client, path):
        _assert_401(prod_client.get(path), "auth.token_missing")

    def test_garbage_token(self, prod_client, path):
        _assert_401(prod_client.get(path, headers=_bearer("garbage")), "auth.token_invalid")

    def test_expired_token(self, prod_client, app, test_user, path):
        token = _token(app, test_user, expires_delta=timedelta(seconds=-10))
        _assert_401(prod_client.get(path, headers=_bearer(token)), "auth.token_expired")

    def test_revoked_token(self, prod_client, app, test_user, path):
        token = _token(app, test_user)
        assert prod_client.post("/api/auth/logout", headers=_bearer(token)).status_code == 200
        _assert_401(prod_client.get(path, headers=_bearer(token)), "auth.token_revoked")

    def test_refresh_token_on_access_endpoint(self, prod_client, app, test_user, path):
        with app.app_context():
            token = create_refresh_token(identity=str(test_user["id"]))
        _assert_401(prod_client.get(path, headers=_bearer(token)), "auth.token_invalid")


class TestRefreshAndLogoutWithoutPropagation:
    """Refresh/logout failure modes (cookie-based refresh, AT-285/AT-326)."""

    def test_refresh_without_cookie(self, prod_client):
        _assert_401(prod_client.post("/api/auth/refresh"), "auth.token_missing")

    def test_refresh_with_access_token_in_header(self, prod_client, app, test_user):
        response = prod_client.post("/api/auth/refresh", headers=_bearer(_token(app, test_user)))
        _assert_401(response, "auth.token_missing")

    def test_logout_without_credentials(self, prod_client):
        _assert_401(prod_client.post("/api/auth/logout"), "auth.token_missing")


class TestRevokedRefreshCookieWithoutPropagation:
    """A replayed refresh cookie keeps its 401 body and still has its cookies deleted."""

    def test_revoked_refresh_cookie_is_rejected_and_cleared(
        self, prod_client, app, test_user, test_organization
    ):
        login = prod_client.post(
            "/api/auth/login",
            json={"username": "testuser", "password": "TestPass123!", "org_slug": test_organization["slug"]},
        )
        refresh_token = prod_client.get_cookie("refresh_token_cookie", path="/api/auth").value
        csrf = {"X-CSRF-TOKEN": prod_client.get_cookie("csrf_refresh_token", path="/").value}
        access = _bearer(login.get_json()["access_token"])
        assert prod_client.post("/api/auth/logout", headers={**access, **csrf}).status_code == 200

        with app.app_context():  # revoked outside the multi-tab grace window
            row = TokenBlacklist.query.filter_by(jti=decode_token(refresh_token)["jti"]).one()
            row.revoked_at = datetime.now(UTC) - timedelta(seconds=60)
            db.session.commit()
        prod_client.set_cookie("refresh_token_cookie", refresh_token, path="/api/auth")
        replay = prod_client.post("/api/auth/refresh", headers=csrf)

        _assert_401(replay, "auth.token_revoked")
        cleared = [c for c in replay.headers.get_all("Set-Cookie") if c.startswith("refresh_token_cookie=;")]
        assert cleared, replay.headers.get_all("Set-Cookie")
