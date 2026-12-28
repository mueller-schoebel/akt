"""User management is admin-only, whatever feature grants a user holds (AT-353).

Owner decision 2026-10-29: there is no delegable user-management right. A
non-admin holding read + write on every feature must still get 403 on every
user-management endpoint. Also covers the role allow-list that admins are
held to (``user_role_guard.validate_role``).
"""

import pytest

from app import db
from app.core.config.constants import PERMISSION_FEATURES
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission

STRONG_PASSWORD = "NewPass123!"


def _endpoints(target_id: int) -> list[tuple[str, str, dict | None]]:
    """Return (method, url, json body) for every user-management endpoint."""
    return [
        ("get", "/api/auth/users", None),
        (
            "post",
            "/api/auth/users",
            {"username": "sneaky", "email": "sneaky@example.com", "password": STRONG_PASSWORD},
        ),
        ("get", f"/api/auth/users/{target_id}", None),
        ("put", f"/api/auth/users/{target_id}", {"email": "taken@example.com"}),
        ("delete", f"/api/auth/users/{target_id}", None),
        ("post", f"/api/auth/users/{target_id}/reset-password", {"password": STRONG_PASSWORD}),
        ("put", f"/api/auth/users/{target_id}/permissions", {"features": ["items:read"]}),
    ]


@pytest.mark.grant_permissions(*PERMISSION_FEATURES)
class TestNonAdminWithAllGrantsIsForbidden:
    """A non-admin with read + write on every feature still cannot manage users."""

    @pytest.mark.parametrize("index", range(7))
    def test_every_user_management_endpoint_is_admin_only(
        self, client, test_user, admin_user, auth_headers, index
    ):
        """Test that each endpoint answers 403 auth.admin_required and changes nothing."""
        held = {p.feature for p in UserPermission.query.filter_by(user_id=test_user["id"]).all()}
        assert {f"{f}:write" for f in PERMISSION_FEATURES} <= held
        user_count = User.query.count()

        method, url, body = _endpoints(admin_user["id"])[index]
        response = getattr(client, method)(url, json=body, headers=auth_headers)

        assert response.status_code == 403, response.get_data(as_text=True)
        assert response.get_json()["error_code"] == "auth.admin_required"
        db.session.expire_all()
        assert User.query.count() == user_count
        target = db.session.get(User, admin_user["id"])
        assert target is not None
        assert target.email == admin_user["email"]
        assert UserPermission.query.filter_by(user_id=admin_user["id"]).count() == 0

    def test_own_account_is_also_admin_only(self, client, test_user, auth_headers):
        """Test that a non-admin cannot promote themselves through user management."""
        response = client.put(
            f"/api/auth/users/{test_user['id']}", json={"role": "admin"}, headers=auth_headers
        )

        assert response.status_code == 403, response.get_data(as_text=True)
        db.session.expire_all()
        assert db.session.get(User, test_user["id"]).role == "user"


class TestRoleAllowList:
    """Admins may only assign a role from USER_ROLES, compared after stripping whitespace."""

    def test_unknown_role_on_create_is_rejected(self, client, admin_auth_headers):
        """Test that creating a user with an unknown role is a 400 and stores nothing."""
        response = client.post(
            "/api/auth/users",
            json={
                "username": "odd",
                "email": "odd@example.com",
                "password": STRONG_PASSWORD,
                "role": "superuser",
            },
            headers=admin_auth_headers,
        )

        assert response.status_code == 400, response.get_data(as_text=True)
        assert response.get_json()["error_code"] == "user.invalid_role"
        assert User.query.filter_by(username="odd").first() is None

    def test_unknown_role_on_update_is_rejected(self, client, admin_auth_headers, test_user):
        """Test that updating to an unknown role is a 400 and leaves the role unchanged."""
        response = client.put(
            f"/api/auth/users/{test_user['id']}",
            json={"role": "superuser"},
            headers=admin_auth_headers,
        )

        assert response.status_code == 400, response.get_data(as_text=True)
        assert response.get_json()["error_code"] == "user.invalid_role"
        db.session.expire_all()
        assert db.session.get(User, test_user["id"]).role == "user"

    def test_padded_role_is_stored_stripped(self, client, admin_auth_headers):
        """Test that whitespace around a valid role is stripped before it is stored."""
        response = client.post(
            "/api/auth/users",
            json={
                "username": "padded",
                "email": "padded@example.com",
                "password": STRONG_PASSWORD,
                "role": " user ",
            },
            headers=admin_auth_headers,
        )

        assert response.status_code == 201, response.get_data(as_text=True)
        assert response.get_json()["user"]["role"] == "user"
