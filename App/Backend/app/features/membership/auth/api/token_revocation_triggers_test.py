"""More events that must end a principal's existing sessions (AT-348 review follow-up).

Password changes (self-service and admin reset), role changes, super-admin and
customer-account revocation, and a token whose ``organization_id`` claim no
longer matches the User row.
"""

import uuid

import pytest
from flask_jwt_extended import create_access_token, decode_token

from app import db
from app.features.membership.auth.domain.token_version import revoke_principal_tokens
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_service import UserService
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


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


def _claims(user, **overrides):
    return {"username": user["username"], "role": user["role"], "organization_id": str(user["organization_id"]), **overrides}


def _access(app, user, **overrides):
    with app.app_context():
        return create_access_token(identity=str(user["id"]), additional_claims=_claims(user, **overrides))


def _bearer(token):
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def _assert_status(response, status, error_code):
    assert response.status_code == status, response.get_data(as_text=True)
    assert response.get_json()["error_code"] == error_code


def test_self_service_password_change_revokes_old_tokens_and_reissues(app, client, admin_user):
    old = _access(app, admin_user)
    response = client.put("/api/auth/profile", headers=_bearer(old), json={"password": "NewAdminPass456!", "current_password": "AdminPass123!"})
    assert response.status_code == 200, response.get_data(as_text=True)
    _assert_status(client.get("/api/auth/profile", headers=_bearer(old)), 401, "auth.token_revoked")
    fresh = response.get_json()["access_token"]
    assert client.get("/api/auth/profile", headers=_bearer(fresh)).status_code == 200
    assert any(c.startswith("refresh_token_cookie=") for c in response.headers.getlist("Set-Cookie"))


def test_profile_update_without_password_keeps_the_session(app, client, admin_user):
    token = _access(app, admin_user)
    response = client.put("/api/auth/profile", headers=_bearer(token), json={"email": "new-admin@example.com", "current_password": "AdminPass123!"})
    assert response.status_code == 200
    assert "access_token" not in response.get_json()
    assert client.get("/api/auth/profile", headers=_bearer(token)).status_code == 200


def test_admin_password_reset_revokes_target_tokens(app, client, admin_user, test_user):
    target_token = _access(app, test_user)
    reset = client.post(
        f"/api/auth/users/{test_user['id']}/reset-password",
        headers=_bearer(_access(app, admin_user)),
        json={"password": "ResetPass789!", "current_password": "AdminPass123!"},
    )
    assert reset.status_code == 200, reset.get_data(as_text=True)
    _assert_status(client.get("/api/auth/profile", headers=_bearer(target_token)), 401, "auth.token_revoked")


def test_role_downgrade_revokes_tokens(app, client, admin_user, backup_admin):
    token = _access(app, admin_user)
    with app.app_context():
        UserService.update_user(admin_user["id"], role="user")
    _assert_status(client.get("/api/auth/users", headers=_bearer(token)), 401, "auth.token_revoked")


def test_unchanged_role_keeps_tokens(app, client, admin_user):
    token = _access(app, admin_user)
    with app.app_context():
        UserService.update_user(admin_user["id"], role="admin")
    assert client.get("/api/auth/users", headers=_bearer(token)).status_code == 200


def test_admin_required_uses_db_role_not_claim(app, client, test_user):
    forged_role = _access(app, test_user, role="admin")
    _assert_status(client.get("/api/auth/users", headers=_bearer(forged_role)), 403, "auth.admin_required")


def test_org_claim_mismatch_rejected(app, client, admin_user):
    token = _access(app, admin_user, organization_id=str(uuid.uuid4()))
    _assert_status(client.get("/api/auth/profile", headers=_bearer(token)), 401, "auth.token_invalid")


def test_super_admin_revocation(app, client):
    with app.app_context():
        admin = SuperAdmin(username="rev-super", email="rev-super@example.com")
        admin.set_password("SuperPass123!")
        db.session.add(admin)
        db.session.commit()
        token = create_access_token(identity=str(admin.id), additional_claims={"tv": admin.token_version})
        assert client.get("/api/auth/profile", headers=_bearer(token)).status_code == 200
        revoke_principal_tokens(admin)
        db.session.commit()
    _assert_status(client.get("/api/auth/profile", headers=_bearer(token)), 401, "auth.token_revoked")


def test_super_admin_password_change_revokes(app):
    with app.app_context():
        admin = SuperAdmin(username="pw-super", email="pw-super@example.com")
        admin.set_password("SuperPass123!")
        db.session.add(admin)
        db.session.commit()
        before = admin.token_version
        admin.set_password("OtherPass456!")
        db.session.commit()
        assert admin.token_version == before + 1


def test_customer_account_revocation(app, client):
    with app.app_context():
        account = CustomerAccount(email="rev-customer@example.com")
        account.set_password("CustomerPass123!")
        db.session.add(account)
        db.session.commit()
        from app.features.membership.auth.domain.auth_service import AuthService

        token = AuthService.generate_tokens(account)["access_token"]
        assert decode_token(token)["tv"] == account.token_version
        assert client.get("/api/public/customer-portal/account/notification-preferences", headers=_bearer(token)).status_code == 200
        revoke_principal_tokens(account)
        db.session.commit()
    _assert_status(client.get("/api/public/customer-portal/account/notification-preferences", headers=_bearer(token)), 401, "auth.token_revoked")


def test_user_set_password_bumps_version(app, admin_user):
    with app.app_context():
        user = db.session.get(User, admin_user["id"])
        before = user.token_version
        UserService.update_password(admin_user["id"], "AnotherPass123!")
        assert db.session.get(User, admin_user["id"]).token_version == before + 1
