"""
Tests for the UserPermission model (AT-137-Model).

Tests cover:
- Grant creation and serialization
- Per-user/per-feature uniqueness constraint
- Required fields
- Cascade delete when the owning user is deleted
"""

import pytest
from sqlalchemy.exc import IntegrityError

from app import db
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission


class TestUserPermissionModel:
    """Test cases for UserPermission model."""

    def test_create_user_permission_success(self, app, test_user):
        """Test successful permission grant creation."""
        with app.app_context():
            permission = UserPermission(user_id=test_user["id"], feature="items")

            db.session.add(permission)
            db.session.commit()

            assert permission.id is not None
            assert permission.user_id == test_user["id"]
            assert permission.feature == "items"
            assert permission.created_at is not None

    def test_user_permission_to_dict(self, app, test_user):
        """Test permission grant serialization."""
        with app.app_context():
            permission = UserPermission(user_id=test_user["id"], feature="draws")
            db.session.add(permission)
            db.session.commit()

            data = permission.to_dict()

            assert data["id"] == permission.id
            assert data["user_id"] == test_user["id"]
            assert data["feature"] == "draws"
            assert data["created_at"] is not None

    def test_user_permission_repr(self, app, test_user):
        """Test permission grant string representation."""
        with app.app_context():
            permission = UserPermission(user_id=test_user["id"], feature="reports")

            repr_str = repr(permission)
            assert "UserPermission" in repr_str
            assert "reports" in repr_str

    def test_user_permission_combinable_multiple_features(self, app, test_user):
        """Test that a single user can hold grants for several features at once."""
        with app.app_context():
            db.session.add_all(
                [
                    UserPermission(user_id=test_user["id"], feature="items"),
                    UserPermission(user_id=test_user["id"], feature="customers"),
                    UserPermission(user_id=test_user["id"], feature="analytics"),
                ]
            )
            db.session.commit()

            grants = (
                db.session.query(UserPermission)
                .filter_by(user_id=test_user["id"])
                .all()
            )
            assert {g.feature for g in grants} == {"items", "customers", "analytics"}

    def test_user_permission_unique_per_user_and_feature(self, app, test_user):
        """Test that the same feature cannot be granted twice to the same user."""
        with app.app_context():
            db.session.add(UserPermission(user_id=test_user["id"], feature="items"))
            db.session.commit()

            db.session.add(UserPermission(user_id=test_user["id"], feature="items"))

            with pytest.raises(IntegrityError):
                db.session.commit()

    def test_user_permission_user_id_required(self, app):
        """Test that user_id is required."""
        with app.app_context():
            permission = UserPermission(feature="items")

            db.session.add(permission)

            with pytest.raises(IntegrityError):
                db.session.commit()

    def test_user_permission_feature_required(self, app, test_user):
        """Test that feature is required."""
        with app.app_context():
            permission = UserPermission(user_id=test_user["id"])

            db.session.add(permission)

            with pytest.raises(IntegrityError):
                db.session.commit()

    def test_user_permission_cascade_deleted_with_user(self, app, test_organization):
        """Test that permission grants are deleted when their user is deleted."""
        with app.app_context():
            user = User(
                username="permuser",
                email="permuser@example.com",
                organization_id=test_organization["id"],
            )
            user.set_password("TestPass123!")
            db.session.add(user)
            db.session.commit()

            db.session.add(UserPermission(user_id=user.id, feature="items"))
            db.session.commit()

            db.session.delete(user)
            db.session.commit()

            remaining = (
                db.session.query(UserPermission).filter_by(user_id=user.id).all()
            )
            assert remaining == []

    def test_user_permission_relationship_from_user(self, app, test_organization):
        """Test that grants are reachable via User.permissions."""
        with app.app_context():
            user = User(
                username="permuser2",
                email="permuser2@example.com",
                organization_id=test_organization["id"],
            )
            user.set_password("TestPass123!")
            db.session.add(user)
            db.session.commit()

            db.session.add(UserPermission(user_id=user.id, feature="items"))
            db.session.add(UserPermission(user_id=user.id, feature="donors"))
            db.session.commit()

            db.session.refresh(user)
            assert {p.feature for p in user.permissions} == {"items", "donors"}
