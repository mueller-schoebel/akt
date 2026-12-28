"""A token must stop working as soon as its principal is deactivated or deleted (AT-348).

Before AT-348 only ``/api/auth/refresh`` re-checked ``User.is_active``; every
other ``@jwt_required`` route trusted the access token until it expired, so a
deactivated user, a user of a soft-deleted organization, or a deleted
principal kept full access for up to the access-token lifetime.
"""

from datetime import UTC, datetime

import pytest
from flask_jwt_extended import create_access_token, create_refresh_token, get_csrf_token

from app import db
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_service import UserService
from app.features.membership.organization.domain.organization_deletion_service import (
    OrganizationDeletionService,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

PROTECTED = ["/api/auth/profile", "/api/auth/users"]


@pytest.fixture(params=[True, False], ids=["propagate", "production"])
def any_client(app, request):
    """Run each case with Flask's testing propagation on and off (AT-332 production path)."""
    app.config["PROPAGATE_EXCEPTIONS"] = None if request.param else False
    try:
        yield app.test_client()
    finally:
        app.config["PROPAGATE_EXCEPTIONS"] = None


def _user_claims(user):
    return {
        "username": user["username"],
        "role": user["role"],
        "organization_id": str(user["organization_id"]),
    }


def _access(app, user):
    with app.app_context():
        return create_access_token(
            identity=str(user["id"]), additional_claims=_user_claims(user)
        )


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _assert_401(response, error_code):
    assert response.status_code == 401, response.get_data(as_text=True)
    assert response.get_json()["error_code"] == error_code


def _set_active(app, user_id, active):
    with app.app_context():
        db.session.get(User, user_id).is_active = active
        db.session.commit()


@pytest.mark.parametrize("path", PROTECTED)
class TestUserStatusOnEveryRequest:
    """The principal's current DB state is checked on every protected request."""

    def test_active_admin_passes(self, app, any_client, admin_user, path):
        assert (
            any_client.get(path, headers=_bearer(_access(app, admin_user))).status_code
            == 200
        )

    def test_deactivated_user_rejected(self, app, any_client, admin_user, path):
        token = _access(app, admin_user)
        _set_active(app, admin_user["id"], False)
        _assert_401(
            any_client.get(path, headers=_bearer(token)),
            "auth.user_not_found_or_inactive",
        )

    def test_deleted_user_rejected(self, app, any_client, admin_user, path):
        token = _access(app, admin_user)
        with app.app_context():
            db.session.delete(db.session.get(User, admin_user["id"]))
            db.session.commit()
        _assert_401(
            any_client.get(path, headers=_bearer(token)),
            "auth.user_not_found_or_inactive",
        )

    def test_user_of_soft_deleted_org_rejected(self, app, any_client, admin_user, path):
        token = _access(app, admin_user)
        with app.app_context():
            org = db.session.get(Organization, admin_user["organization_id"])
            org.deleted_at = datetime.now(UTC).replace(tzinfo=None)
            db.session.commit()
        _assert_401(
            any_client.get(path, headers=_bearer(token)), "auth.organization_deleted"
        )


def test_deleted_super_admin_rejected(app, client):
    with app.app_context():
        admin = SuperAdmin(username="gone-super", email="gone-super@example.com")
        admin.set_password("SuperPass123!")
        db.session.add(admin)
        db.session.commit()
        token = create_access_token(identity=str(admin.id))
        db.session.delete(admin)
        db.session.commit()
    _assert_401(
        client.get("/api/auth/profile", headers=_bearer(token)),
        "auth.user_not_found_or_inactive",
    )


def test_refresh_of_deactivated_user_rejected_and_cookie_cleared(
    app, client, admin_user
):
    with app.app_context():
        refresh = create_refresh_token(
            identity=str(admin_user["id"]), additional_claims=_user_claims(admin_user)
        )
    _set_active(app, admin_user["id"], False)
    client.set_cookie("refresh_token_cookie", refresh, path="/api/auth")
    response = client.post(
        "/api/auth/refresh", headers={"X-CSRF-TOKEN": get_csrf_token(refresh)}
    )
    assert response.status_code == 401
    assert response.get_json()["error_code"] == "auth.user_not_found_or_inactive"
    cleared = [
        c
        for c in response.headers.getlist("Set-Cookie")
        if c.startswith("refresh_token_cookie=")
    ]
    assert cleared and ("Max-Age=0" in cleared[0] or "01 Jan 1970" in cleared[0])


@pytest.fixture
def backup_admin(app, test_organization):
    """A second active admin, so ``admin_user`` is not the org's last admin (#991)."""
    with app.app_context():
        user = User(username="backupadmin", email="backup.admin@example.com", role="admin",
                    organization_id=test_organization["id"])
        user.set_password("BackupPass123!")
        db.session.add(user)
        db.session.commit()
        return user.id


class TestTokensRevokedOnDeactivation:
    """Tokens issued before a deactivation / org soft-delete stay dead after reactivation / restore."""

    def test_deactivate_then_reactivate_keeps_old_token_revoked(
        self, app, client, admin_user, backup_admin
    ):
        token = _access(app, admin_user)
        with app.app_context():
            UserService.deactivate_user(admin_user["id"])
            UserService.activate_user(admin_user["id"])
        _assert_401(
            client.get("/api/auth/profile", headers=_bearer(token)),
            "auth.token_revoked",
        )

    def test_update_user_is_active_false_revokes(self, app, client, admin_user, backup_admin):
        token = _access(app, admin_user)
        with app.app_context():
            UserService.update_user(admin_user["id"], is_active=False)
            UserService.update_user(admin_user["id"], is_active=True)
        _assert_401(
            client.get("/api/auth/profile", headers=_bearer(token)),
            "auth.token_revoked",
        )

    def test_real_login_after_reactivation_works(self, app, client, admin_user, backup_admin, test_organization):
        old = _access(app, admin_user)
        with app.app_context():
            UserService.deactivate_user(admin_user["id"])
            UserService.activate_user(admin_user["id"])
        login = client.post(
            "/api/auth/login",
            json={"username": "adminuser", "password": "AdminPass123!", "org_slug": test_organization["slug"]},
        )
        assert login.status_code == 200, login.get_data(as_text=True)
        fresh = login.get_json()["access_token"]
        assert client.get("/api/auth/profile", headers=_bearer(fresh)).status_code == 200
        _assert_401(client.get("/api/auth/profile", headers=_bearer(old)), "auth.token_revoked")

    def test_org_soft_delete_then_restore_keeps_old_token_revoked(
        self, app, client, admin_user
    ):
        token = _access(app, admin_user)
        with app.app_context():
            OrganizationDeletionService.soft_delete_organization(
                admin_user["organization_id"]
            )
            OrganizationDeletionService.restore_organization(
                admin_user["organization_id"]
            )
        _assert_401(
            client.get("/api/auth/profile", headers=_bearer(token)),
            "auth.token_revoked",
        )
