"""Per-principal owner id and absolute session lifetime in refresh rotation (#996, PR 1).

Customer-portal sessions are capped by ``CUSTOMER_SESSION_MAX_AGE``,
org/super-admin sessions keep ``AUTH_SESSION_MAX_AGE``; neither setting may
affect the other principal type. Rows written by a customer rotation carry the
``customer_account_id`` so they cascade with the account.
"""

import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from flask_jwt_extended import decode_token

from app import db
from app.core.shared.exceptions import AuthenticationError
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.user_model import User
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

EXPIRED = timedelta(seconds=-1)


@contextmanager
def _config(app, key, value):
    had, old = key in app.config, app.config.get(key)
    app.config[key] = value
    try:
        yield
    finally:
        if had:
            app.config[key] = old
        else:
            app.config.pop(key, None)


def _customer():
    account = CustomerAccount(email=f"{uuid.uuid4().hex[:8]}@example.com")
    account.set_password("SecurePass123!")
    db.session.add(account)
    db.session.commit()
    return account


def _super_admin():
    admin = SuperAdmin(username="rotroot", email="rotroot@example.com")
    admin.set_password("RootPass123!")
    db.session.add(admin)
    db.session.commit()
    return admin


def _refresh_claims(principal):
    return decode_token(AuthService.generate_tokens(principal)["refresh_token"])


def _row(jti):
    return TokenBlacklist.query.filter_by(jti=jti).one()


class TestCustomerRotation:
    """Rotation of a customer refresh token (caller: ``/account/session/refresh``, #996)."""

    def test_successor_carries_family_and_auth_time(self, app):
        with app.app_context():
            account = _customer()
            claims = _refresh_claims(account)

            successor = decode_token(AuthService.rotate_refresh_token(account, claims)["refresh_token"])

            assert claims["fid"] and successor["fid"] == claims["fid"]
            assert successor["auth_time"] == claims["auth_time"]

    @pytest.mark.parametrize(("offset", "expired"), [(-5, False), (0, True), (5, True)])
    def test_cap_boundary_is_measured_from_auth_time(self, app, offset, expired):
        """Session age = now - auth_time; ``>=`` the cap ends it (5 s before: rotates; at/after: expired)."""
        with app.app_context():
            account = _customer()
            cap = app.config["CUSTOMER_SESSION_MAX_AGE"]
            claims = _refresh_claims(account)
            claims["auth_time"] = int(datetime.now(UTC).timestamp() - cap.total_seconds()) - offset

            if expired:
                with pytest.raises(AuthenticationError) as exc_info:
                    AuthService.rotate_refresh_token(account, claims)
                assert exc_info.value.error_code == "auth.session_expired"
            else:
                AuthService.rotate_refresh_token(account, claims)

    def test_revoked_row_carries_customer_account_id(self, app):
        with app.app_context():
            account = _customer()
            claims = _refresh_claims(account)

            AuthService.rotate_refresh_token(account, claims)

            row = _row(claims["jti"])
            assert row.customer_account_id == account.id
            assert row.user_id is None

    def test_customer_session_max_age_ends_customer_session(self, app):
        with app.app_context(), _config(app, "CUSTOMER_SESSION_MAX_AGE", EXPIRED):
            account = _customer()
            claims = _refresh_claims(account)

            with pytest.raises(AuthenticationError) as exc_info:
                AuthService.rotate_refresh_token(account, claims)

            assert exc_info.value.error_code == "auth.session_expired"
            assert _row(claims["jti"]).customer_account_id == account.id

    def test_admin_session_max_age_does_not_apply_to_customers(self, app):
        with app.app_context(), _config(app, "AUTH_SESSION_MAX_AGE", EXPIRED):
            account = _customer()

            AuthService.rotate_refresh_token(account, _refresh_claims(account))


class TestAdminRotationUnchanged:
    """Org-user and super-admin rotation behave exactly as before."""

    def test_org_user_row_carries_user_id(self, app, test_user):
        with app.app_context():
            user = db.session.get(User, test_user["id"])
            claims = _refresh_claims(user)

            AuthService.rotate_refresh_token(user, claims)

            row = _row(claims["jti"])
            assert row.user_id == user.id
            assert row.customer_account_id is None
            assert row.family_id == claims["fid"]

    def test_super_admin_row_has_no_owner_id(self, app):
        with app.app_context():
            admin = _super_admin()
            claims = _refresh_claims(admin)

            AuthService.rotate_refresh_token(admin, claims)

            row = _row(claims["jti"])
            assert row.user_id is None
            assert row.customer_account_id is None

    def test_customer_session_max_age_does_not_apply_to_admins(self, app):
        with app.app_context(), _config(app, "CUSTOMER_SESSION_MAX_AGE", EXPIRED):
            admin = _super_admin()

            AuthService.rotate_refresh_token(admin, _refresh_claims(admin))

    def test_auth_session_max_age_still_ends_admin_session(self, app):
        with app.app_context(), _config(app, "AUTH_SESSION_MAX_AGE", EXPIRED):
            admin = _super_admin()

            with pytest.raises(AuthenticationError) as exc_info:
                AuthService.rotate_refresh_token(admin, _refresh_claims(admin))

            assert exc_info.value.error_code == "auth.session_expired"
