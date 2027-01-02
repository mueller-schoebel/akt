"""Tests for authentication service business logic."""

import pytest
from prometheus_client import REGISTRY

from app import db
from app.core.shared.exceptions import AuthenticationError
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import (
    Organization,
)
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin


class TestAuthenticateUser:
    """Test cases for AuthService.authenticate_user with org-scoped and global lookups."""

    def test_authenticates_user_scoped_to_org(self, app):
        """Test that a matching username within the given org's slug authenticates."""
        with app.app_context():
            org = Organization(name="Test Verein", slug="test-verein")
            db.session.add(org)
            db.session.commit()

            user = User(
                username="admin", email="admin@test-verein.example.com", organization_id=org.id
            )
            user.set_password("AdminPass123!")
            db.session.add(user)
            db.session.commit()

            authenticated = AuthService.authenticate_user(
                "admin", "AdminPass123!", org_slug="test-verein"
            )

            assert authenticated.id == user.id

    def test_same_username_different_org_slug_does_not_authenticate(self, app):
        """Test that a username matching a DIFFERENT org's user does not authenticate."""
        with app.app_context():
            org_a = Organization(name="Org A", slug="org-a")
            org_b = Organization(name="Org B", slug="org-b")
            db.session.add_all([org_a, org_b])
            db.session.commit()

            user_a = User(username="admin", email="a@org-a.example.com", organization_id=org_a.id)
            user_a.set_password("AdminPass123!")
            db.session.add(user_a)
            db.session.commit()

            with pytest.raises(AuthenticationError):
                AuthService.authenticate_user(
                    "admin", "AdminPass123!", org_slug="org-b"
                )

    def test_unknown_org_slug_does_not_authenticate(self, app):
        """Test that an org_slug matching no organization fails cleanly."""
        with app.app_context(), pytest.raises(AuthenticationError):
            AuthService.authenticate_user(
                "admin", "AdminPass123!", org_slug="nonexistent-slug"
            )

    def test_authenticates_super_admin_without_org_slug(self, app):
        """Test that omitting org_slug authenticates against SuperAdmin, not User."""
        with app.app_context():
            super_admin = SuperAdmin(username="root", email="root@example.com")
            super_admin.set_password("RootPass123!")
            db.session.add(super_admin)
            db.session.commit()

            authenticated = AuthService.authenticate_user("root", "RootPass123!")

            assert isinstance(authenticated, SuperAdmin)
            assert authenticated.id == super_admin.id

    def test_user_credentials_do_not_authenticate_without_org_slug(self, app):
        """Test that a User's own credentials cannot log in via the SuperAdmin (no-slug) path."""
        with app.app_context():
            org = Organization(name="Test Verein", slug="test-verein")
            db.session.add(org)
            db.session.commit()

            user = User(
                username="admin", email="admin@test-verein.example.com", organization_id=org.id
            )
            user.set_password("AdminPass123!")
            db.session.add(user)
            db.session.commit()

            with pytest.raises(AuthenticationError):
                AuthService.authenticate_user("admin", "AdminPass123!")

    def test_authenticate_user_rejects_soft_deleted_organization(self, app):
        """Test that login against a soft-deleted org's slug fails like a bad org_slug."""
        with app.app_context():
            org = Organization(name="Test Verein", slug="test-soft-delete-org")
            db.session.add(org)
            db.session.commit()

            user = User(
                username="admin", email="admin@soft-delete.example.com", organization_id=org.id
            )
            user.set_password("AdminPass123!")
            db.session.add(user)
            db.session.commit()

            # Soft-delete the organization
            from datetime import UTC, datetime
            org.deleted_at = datetime.now(UTC)
            db.session.commit()

            # Attempting to authenticate should fail with the same error as a nonexistent slug
            with pytest.raises(AuthenticationError) as exc_info:
                AuthService.authenticate_user(
                    "admin", "AdminPass123!", org_slug="test-soft-delete-org"
                )

            # Verify it's the same error code as a nonexistent slug
            assert exc_info.value.error_code == "auth.invalid_credentials"

    def test_successful_login_increments_login_attempts_total(self, app):
        """Test that a successful login increments tombola_login_attempts_total{result="success"}."""
        with app.app_context():
            org = Organization(name="Metrics Verein", slug="metrics-verein")
            db.session.add(org)
            db.session.commit()

            user = User(
                username="metricsuser",
                email="metricsuser@test.example.com",
                organization_id=org.id,
            )
            user.set_password("MetricsPass123!")
            db.session.add(user)
            db.session.commit()

            before = (
                REGISTRY.get_sample_value(
                    "tombola_login_attempts_total",
                    {"principal_type": "user", "result": "success"},
                )
                or 0
            )

            AuthService.authenticate_user(
                "metricsuser", "MetricsPass123!", org_slug="metrics-verein"
            )

            after = REGISTRY.get_sample_value(
                "tombola_login_attempts_total",
                {"principal_type": "user", "result": "success"},
            )
            assert after == before + 1

    def test_failed_login_increments_login_attempts_total_with_error_code(self, app):
        """Test that a failed login increments the counter labelled with its error_code."""
        with app.app_context():
            before = (
                REGISTRY.get_sample_value(
                    "tombola_login_attempts_total",
                    {"principal_type": "user", "result": "auth.invalid_credentials"},
                )
                or 0
            )

            with pytest.raises(AuthenticationError):
                AuthService.authenticate_user(
                    "nobody", "wrong-password", org_slug="nonexistent-slug"
                )

            after = REGISTRY.get_sample_value(
                "tombola_login_attempts_total",
                {"principal_type": "user", "result": "auth.invalid_credentials"},
            )
            assert after == before + 1


class TestGenerateTokens:
    """Test cases for AuthService.generate_tokens with dual principal types."""

    def test_user_token_includes_organization_id(self, app):
        """Test that a User's token carries the organization_id claim."""
        from flask_jwt_extended import decode_token

        with app.app_context():
            org = Organization(name="Test Verein", slug="test-verein")
            db.session.add(org)
            db.session.commit()

            user = User(
                username="admin", email="admin@test-verein.example.com", organization_id=org.id
            )
            user.set_password("AdminPass123!")
            db.session.add(user)
            db.session.commit()

            tokens = AuthService.generate_tokens(user)
            decoded = decode_token(tokens["access_token"])

            assert decoded["organization_id"] == str(org.id)
            assert decoded["username"] == "admin"

    def test_user_token_is_demo_org_reflects_the_real_organization_state(self, app):
        """Test that is_demo_org in the JWT is read fresh from Organization.is_demo.

        Lets the frontend hide admin-only affordances (e.g. user
        management) that make no sense for the shared demo org (AT-152)
        without an extra round-trip. Never relied upon for backend
        enforcement — see UserService.reject_if_demo_org, which always
        re-checks the database directly.
        """
        from flask_jwt_extended import decode_token

        with app.app_context():
            regular_org = Organization(name="Regular Verein", slug="regular-verein")
            demo_org = Organization(
                name="Demo Organisation", slug="demo-test-org", is_demo=True
            )
            db.session.add_all([regular_org, demo_org])
            db.session.commit()

            regular_user = User(
                username="regularadmin",
                email="regularadmin@test.example.com",
                organization_id=regular_org.id,
            )
            regular_user.set_password("AdminPass123!")
            demo_user = User(
                username="demoadmin",
                email="demoadmin@test.example.com",
                organization_id=demo_org.id,
            )
            demo_user.set_password("AdminPass123!")
            db.session.add_all([regular_user, demo_user])
            db.session.commit()

            regular_decoded = decode_token(
                AuthService.generate_tokens(regular_user)["access_token"]
            )
            demo_decoded = decode_token(
                AuthService.generate_tokens(demo_user)["access_token"]
            )

            assert regular_decoded["is_demo_org"] is False
            assert demo_decoded["is_demo_org"] is True

    def test_super_admin_token_omits_organization_id(self, app):
        """Test that a SuperAdmin's token carries no organization_id claim at all."""
        from flask_jwt_extended import decode_token

        with app.app_context():
            super_admin = SuperAdmin(username="root", email="root@example.com")
            super_admin.set_password("RootPass123!")
            db.session.add(super_admin)
            db.session.commit()

            tokens = AuthService.generate_tokens(super_admin)
            decoded = decode_token(tokens["access_token"])

            assert "organization_id" not in decoded
            assert decoded["username"] == "root"


class TestRotateRefreshToken:
    """Refresh rotation: the presented token is revoked exactly once (AT-285)."""

    def _super_admin(self):
        super_admin = SuperAdmin(username="rotator", email="rotator@example.com")
        super_admin.set_password("RootPass123!")
        db.session.add(super_admin)
        db.session.commit()
        return super_admin

    def test_rotation_revokes_old_token_and_issues_new_pair(self, app):
        from flask_jwt_extended import decode_token

        with app.app_context():
            admin = self._super_admin()
            old = decode_token(AuthService.generate_tokens(admin)["refresh_token"])

            new_tokens = AuthService.rotate_refresh_token(admin, old)

            assert TokenBlacklist.is_jti_blacklisted(old["jti"])
            assert decode_token(new_tokens["refresh_token"])["jti"] != old["jti"]

    def test_second_rotation_of_same_token_is_rejected(self, app):
        from flask_jwt_extended import decode_token

        with app.app_context():
            admin = self._super_admin()
            old = decode_token(AuthService.generate_tokens(admin)["refresh_token"])
            AuthService.rotate_refresh_token(admin, old)

            with pytest.raises(AuthenticationError) as exc_info:
                AuthService.rotate_refresh_token(admin, old)

            assert exc_info.value.error_code == "auth.token_revoked"
