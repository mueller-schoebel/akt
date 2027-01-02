"""Tests for UserPermissionService (AT-167, read/write levels AT-353)."""

import pytest

from app.core.shared.exceptions import NotFoundError, PermissionError, ValidationError
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission
from app.features.membership.auth.domain.user_permission_service import (
    UserPermissionService,
)


class TestUserPermissionService:
    """Test cases for UserPermissionService.set_user_permissions."""

    @pytest.fixture
    def admin_actor(self, db_session, admin_user):
        """Return the org admin as the acting user (the actor is mandatory)."""
        return db_session.get(User, admin_user["id"])

    @pytest.fixture
    def target_user(self, db_session, test_organization):
        """Create a plain non-admin user to grant permissions to."""
        user = User(
            username="granteeuser",
            email="grantee@example.com",
            role="user",
            organization_id=test_organization["id"],
        )
        user.set_password("TestPass123!")
        db_session.add(user)
        db_session.commit()
        return user

    def test_grants_the_given_features(
        self, db_session, admin_actor, test_organization, target_user
    ):
        """Test that a fresh set of features creates matching grant rows."""
        UserPermissionService.set_user_permissions(
            target_user.id,
            ["items:write", "draws:read"],
            organization_id=test_organization["id"],
            actor=admin_actor,
        )

        granted = {
            p.feature
            for p in UserPermission.query.filter_by(user_id=target_user.id).all()
        }
        assert granted == {"items:read", "items:write", "draws:read"}

    def test_revokes_features_not_in_the_new_list(
        self, db_session, admin_actor, test_organization, target_user
    ):
        """Test that calling again with a smaller list removes the dropped grant."""
        UserPermissionService.set_user_permissions(
            target_user.id,
            ["items:write", "draws:read"],
            organization_id=test_organization["id"],
            actor=admin_actor,
        )

        UserPermissionService.set_user_permissions(
            target_user.id,
            ["items:read"],
            organization_id=test_organization["id"],
            actor=admin_actor,
        )

        granted = {
            p.feature
            for p in UserPermission.query.filter_by(user_id=target_user.id).all()
        }
        assert granted == {"items:read"}

    def test_empty_list_revokes_all_grants(
        self, db_session, admin_actor, test_organization, target_user
    ):
        """Test that an empty list clears all existing grants."""
        UserPermissionService.set_user_permissions(
            target_user.id,
            ["items:write", "draws:read"],
            organization_id=test_organization["id"],
            actor=admin_actor,
        )

        UserPermissionService.set_user_permissions(
            target_user.id,
            [],
            organization_id=test_organization["id"],
            actor=admin_actor,
        )

        assert UserPermission.query.filter_by(user_id=target_user.id).count() == 0

    def test_rejects_unknown_feature(
        self, db_session, admin_actor, test_organization, target_user
    ):
        """Test that an unrecognized feature key is rejected before any write."""
        with pytest.raises(ValidationError) as exc_info:
            UserPermissionService.set_user_permissions(
                target_user.id,
                ["items:read", "not-a-real-feature"],
                organization_id=test_organization["id"],
                actor=admin_actor,
            )

        assert exc_info.value.error_code == "user.invalid_permission_feature"
        assert "Allowed: " in str(exc_info.value)
        assert "donors:read" in str(exc_info.value)
        assert UserPermission.query.filter_by(user_id=target_user.id).count() == 0

    def test_raises_not_found_for_missing_user(
        self, db_session, admin_actor, test_organization
    ):
        """Test that a nonexistent user id raises NotFoundError."""
        with pytest.raises(NotFoundError):
            UserPermissionService.set_user_permissions(
                999999,
                ["items:read"],
                organization_id=test_organization["id"],
                actor=admin_actor,
            )

    def test_raises_not_found_for_user_in_a_different_org(
        self, db_session, admin_actor, test_organization, target_user
    ):
        """Test that scoping to a different org treats an existing user as not found."""
        with pytest.raises(NotFoundError):
            UserPermissionService.set_user_permissions(
                target_user.id,
                ["items:read"],
                organization_id="00000000-0000-0000-0000-000000000000",
                actor=admin_actor,
            )

    def test_rejects_demo_org(
        self, db_session, admin_actor, test_organization, target_user
    ):
        """Test that the shared demo org's admin cannot set another user's permissions."""
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        organization = db_session.get(Organization, test_organization["id"])
        organization.is_demo = True
        db_session.commit()

        with pytest.raises(PermissionError) as exc_info:
            UserPermissionService.set_user_permissions(
                target_user.id,
                ["items:read"],
                organization_id=test_organization["id"],
                actor=admin_actor,
            )

        assert exc_info.value.error_code == "user.demo_org_restricted"

    def test_rejects_bare_legacy_feature_key(
        self, db_session, admin_actor, test_organization, target_user
    ):
        """Test that a pre-AT-353 bare feature key without a level is rejected."""
        with pytest.raises(ValidationError) as exc_info:
            UserPermissionService.set_user_permissions(
                target_user.id,
                ["items"],
                organization_id=test_organization["id"],
                actor=admin_actor,
            )

        assert exc_info.value.error_code == "user.invalid_permission_feature"

    def test_write_grant_implies_read(
        self, db_session, admin_actor, test_organization, target_user
    ):
        """Test that granting write alone also stores the matching read grant."""
        result = UserPermissionService.set_user_permissions(
            target_user.id,
            ["donors:write"],
            organization_id=test_organization["id"],
            actor=admin_actor,
        )

        assert result == ["donors:read", "donors:write"]

    def test_actor_is_required(self, db_session, test_organization, target_user):
        """Test that omitting the actor fails loudly instead of skipping the admin check."""
        with pytest.raises(TypeError):
            UserPermissionService.set_user_permissions(  # type: ignore[call-arg]
                target_user.id, ["items:read"], organization_id=test_organization["id"]
            )

        assert UserPermission.query.filter_by(user_id=target_user.id).count() == 0

    def test_rejects_non_admin_actor(
        self, db_session, test_organization, target_user, test_user
    ):
        """Test that a non-admin actor is rejected even if a route forgot ``admin_required``."""
        actor = db_session.get(User, test_user["id"])

        with pytest.raises(PermissionError) as exc_info:
            UserPermissionService.set_user_permissions(
                target_user.id,
                ["items:read"],
                organization_id=test_organization["id"],
                actor=actor,
            )

        assert exc_info.value.error_code == "auth.admin_required"
        assert UserPermission.query.filter_by(user_id=target_user.id).count() == 0
