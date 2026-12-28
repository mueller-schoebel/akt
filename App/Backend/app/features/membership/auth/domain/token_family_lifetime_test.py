"""Per-principal lifetimes and owner ids in session-family revocation (#996, PR 1).

Customer-portal refresh tokens live 30 days, org/super-admin ones use the app
config. A family marker must live at least as long as the longest token of its
family, otherwise the cleanup drops it early and un-rotated sibling tokens of a
revoked family become valid again. Revocation rows must name their owner so the
``customer_account`` CASCADE removes them with the account.

Customer tokens carry no ``fid`` yet (that arrives with the cookie endpoints);
the tests add one to the decoded claims to exercise the family path.
"""

import uuid
from datetime import UTC, datetime, timedelta

from flask_jwt_extended import decode_token

from app import db
from app.core.config.constants import CUSTOMER_REFRESH_TOKEN_EXPIRES, TOKEN_TYPE_REFRESH
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.token_family import (
    handle_refresh_reuse,
    refresh_lifetime_for,
    revoke_session_tokens,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

TOLERANCE = timedelta(minutes=1)


def _customer():
    account = CustomerAccount(email=f"{uuid.uuid4().hex[:8]}@example.com")
    account.set_password("SecurePass123!")
    db.session.add(account)
    db.session.commit()
    return account


def _super_admin():
    admin = SuperAdmin(username="famroot", email="famroot@example.com")
    admin.set_password("RootPass123!")
    db.session.add(admin)
    db.session.commit()
    return admin


def _claims(principal, kind="refresh", fid=None):
    claims = decode_token(AuthService.generate_tokens(principal)[f"{kind}_token"])
    if fid is not None:
        claims["fid"] = fid
    return claims


def _config_refresh_lifetime(app):
    lifetime = app.config["JWT_REFRESH_TOKEN_EXPIRES"]
    return lifetime if isinstance(lifetime, timedelta) else timedelta(seconds=lifetime)


def _marker_ttl(family_id):
    marker = TokenBlacklist.query.filter_by(jti=family_id).one()
    expires_at = marker.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at - datetime.now(UTC)


def _row(jti):
    return TokenBlacklist.query.filter_by(jti=jti).one()


class TestRefreshLifetimeFor:
    """``refresh_lifetime_for`` picks the lifetime by principal type."""

    def test_customer_claims_get_the_customer_refresh_lifetime(self, app):
        with app.app_context():
            assert refresh_lifetime_for({"principal_type": "customer_account"}) == CUSTOMER_REFRESH_TOKEN_EXPIRES

    def test_org_and_super_admin_claims_keep_the_config_lifetime(self, app):
        with app.app_context():
            expected = _config_refresh_lifetime(app)
            assert refresh_lifetime_for({"organization_id": "x", "sub": "1"}) == expected
            assert refresh_lifetime_for({"username": "root", "sub": "1"}) == expected

    def test_only_the_exact_customer_principal_type_counts(self, app):
        with app.app_context():
            assert refresh_lifetime_for({"principal_type": "customer"}) == _config_refresh_lifetime(app)

    def test_customer_marker_lifetime_covers_the_customer_token(self, app):
        """The marker TTL never ends before a freshly issued customer refresh token does."""
        with app.app_context():
            claims = _claims(_customer())
            token_end = datetime.fromtimestamp(claims["exp"], tz=UTC)
            assert datetime.now(UTC) + refresh_lifetime_for(claims) >= token_end - TOLERANCE


class TestRevokeSessionTokens:
    """Logout revocation: owner ids and family-marker TTL per principal type."""

    def test_customer_rows_carry_customer_account_id_and_marker_lives_30_days(self, app):
        with app.app_context():
            account = _customer()
            fid = str(uuid.uuid4())
            access, refresh = _claims(account, "access", fid), _claims(account, "refresh", fid)

            revoke_session_tokens([access, refresh])

            for claims in (access, refresh):
                row = _row(claims["jti"])
                assert row.customer_account_id == account.id
                assert row.user_id is None
            assert abs(_marker_ttl(fid) - CUSTOMER_REFRESH_TOKEN_EXPIRES) < TOLERANCE

    def test_customer_rows_cascade_with_the_account(self, app):
        with app.app_context():
            account = _customer()
            claims = _claims(account)
            revoke_session_tokens([claims])

            db.session.delete(account)
            db.session.commit()

            assert TokenBlacklist.query.filter_by(jti=claims["jti"]).first() is None
            # The family marker has no owner column on purpose (it is shared by
            # all principals of a family): it stays until its TTL, holding only a UUID.
            marker = TokenBlacklist.query.filter_by(jti=claims["fid"], token_type="family").one()
            assert marker.customer_account_id is None and marker.user_id is None

    def test_org_user_unchanged(self, app, test_user):
        with app.app_context():
            user = db.session.get(User, test_user["id"])
            claims = _claims(user)

            revoke_session_tokens([claims])

            row = _row(claims["jti"])
            assert row.user_id == user.id
            assert row.customer_account_id is None
            assert abs(_marker_ttl(claims["fid"]) - _config_refresh_lifetime(app)) < TOLERANCE

    def test_super_admin_unchanged(self, app):
        with app.app_context():
            claims = _claims(_super_admin())

            revoke_session_tokens([claims])

            row = _row(claims["jti"])
            assert row.user_id is None
            assert row.customer_account_id is None
            assert abs(_marker_ttl(claims["fid"]) - _config_refresh_lifetime(app)) < TOLERANCE


class TestHandleRefreshReuse:
    """Reuse after the grace window revokes the family with the principal's lifetime."""

    def _revoked_long_ago(self, claims, **owner):
        AuthService.revoke_token(
            jti=claims["jti"],
            token_type=TOKEN_TYPE_REFRESH,
            expires_at=datetime.fromtimestamp(claims["exp"], tz=UTC),
            family_id=claims["fid"],
            **owner,
        )
        _row(claims["jti"]).revoked_at = datetime.now(UTC) - timedelta(hours=1)
        db.session.commit()

    def test_customer_reuse_marker_lives_30_days(self, app):
        with app.app_context():
            account = _customer()
            claims = _claims(account, fid=str(uuid.uuid4()))
            self._revoked_long_ago(claims, customer_account_id=account.id)

            assert handle_refresh_reuse(claims) is False
            assert abs(_marker_ttl(claims["fid"]) - CUSTOMER_REFRESH_TOKEN_EXPIRES) < TOLERANCE

    def test_super_admin_reuse_marker_unchanged(self, app):
        with app.app_context():
            claims = _claims(_super_admin())
            self._revoked_long_ago(claims)

            assert handle_refresh_reuse(claims) is False
            assert abs(_marker_ttl(claims["fid"]) - _config_refresh_lifetime(app)) < TOLERANCE
