"""
Tests for User model.

Tests cover:
- User creation
- Password hashing
- Password verification
- User serialization
- Role management
"""

import pytest
from sqlalchemy.exc import IntegrityError

from app import db
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_permission_model import UserPermission
from app.features.membership.organization.domain.organization_model import Organization


class TestUserModel:
    """Test cases for User model."""

    def test_create_user(self, db_session, test_organization):
        """Test creating a new user."""
        user = User(
            username="newuser",
            email="newuser@example.com",
            organization_id=test_organization["id"],
        )
        user.set_password("TestPass123!")

        db_session.add(user)
        db_session.commit()

        assert user.id is not None
        assert user.username == "newuser"
        assert user.email == "newuser@example.com"
        assert user.role == "user"  # Default role
        assert user.created_at is not None

    def test_password_hashing(self, db_session, test_organization):
        """Test that password is hashed and not stored as plain text."""
        user = User(
            username="testuser",
            email="test@example.com",
            organization_id=test_organization["id"],
        )
        password = "PlainPassword123!"
        user.set_password(password)

        # Password should not be stored as plain text
        assert user.password_hash != password
        assert len(user.password_hash) > 50  # Bcrypt hashes are long

    def test_password_verification(self, db_session, test_organization):
        """Test password verification."""
        user = User(
            username="testuser",
            email="test@example.com",
            organization_id=test_organization["id"],
        )
        password = "CorrectPassword123!"
        user.set_password(password)

        # Correct password should verify
        assert user.check_password(password) is True

        # Incorrect password should not verify
        assert user.check_password("WrongPassword123!") is False

    def test_user_to_dict(self, db_session, test_organization):
        """Test user serialization to dictionary."""
        user = User(
            username="testuser",
            email="test@example.com",
            role="admin",
            organization_id=test_organization["id"],
        )
        user.set_password("TestPass123!")

        db_session.add(user)
        db_session.commit()

        user_dict = user.to_dict()

        assert "id" in user_dict
        assert user_dict["username"] == "testuser"
        assert user_dict["email"] == "test@example.com"
        assert user_dict["role"] == "admin"
        assert "created_at" in user_dict
        assert "password_hash" not in user_dict  # Should not expose password

    def test_user_default_role(self, db_session, test_organization):
        """Test that default role is 'user'."""
        user = User(
            username="testuser",
            email="test@example.com",
            organization_id=test_organization["id"],
        )
        user.set_password("TestPass123!")

        db_session.add(user)
        db_session.commit()

        assert user.role == "user"

    def test_user_admin_role(self, db_session, test_organization):
        """Test creating user with admin role."""
        user = User(
            username="adminuser",
            email="admin@example.com",
            role="admin",
            organization_id=test_organization["id"],
        )
        user.set_password("AdminPass123!")

        db_session.add(user)
        db_session.commit()

        assert user.role == "admin"

    def test_unique_username_constraint_within_org(self, db_session, test_organization):
        """Test that username must be unique within an organization."""
        user1 = User(
            username="sameuser",
            email="user1@example.com",
            organization_id=test_organization["id"],
        )
        user1.set_password("TestPass123!")
        db_session.add(user1)
        db_session.commit()

        # Try to create another user with same username in the same org
        user2 = User(
            username="sameuser",
            email="user2@example.com",
            organization_id=test_organization["id"],
        )
        user2.set_password("TestPass123!")
        db_session.add(user2)

        with pytest.raises(IntegrityError):
            db_session.commit()

    def test_unique_email_constraint_within_org(self, db_session, test_organization):
        """Test that email must be unique within an organization."""
        user1 = User(
            username="user1",
            email="same@example.com",
            organization_id=test_organization["id"],
        )
        user1.set_password("TestPass123!")
        db_session.add(user1)
        db_session.commit()

        # Try to create another user with same email in the same org
        user2 = User(
            username="user2",
            email="same@example.com",
            organization_id=test_organization["id"],
        )
        user2.set_password("TestPass123!")
        db_session.add(user2)

        with pytest.raises(IntegrityError):
            db_session.commit()

    def test_same_username_allowed_across_orgs(self, db_session, test_organization):
        """Test that two organizations may each have a user with the same username."""
        from app import db
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        other_org = Organization(name="Other Org", slug="other-org")
        db.session.add(other_org)
        db.session.commit()

        user1 = User(
            username="sameuser",
            email="user1@example.com",
            organization_id=test_organization["id"],
        )
        user1.set_password("TestPass123!")
        db_session.add(user1)
        db_session.commit()

        user2 = User(
            username="sameuser",
            email="user2@example.com",
            organization_id=other_org.id,
        )
        user2.set_password("TestPass123!")
        db_session.add(user2)
        db_session.commit()  # Should not raise

        assert user1.id != user2.id

    def test_user_repr(self, db_session, test_organization):
        """Test user string representation."""
        user = User(
            username="testuser",
            email="test@example.com",
            organization_id=test_organization["id"],
        )

        repr_str = repr(user)
        assert "testuser" in repr_str

    def test_user_to_dict_includes_granted_permissions(self, db_session, test_organization):
        """Test user serialization includes the raw list of granted features."""
        user = User(
            username="permuser",
            email="permuser@example.com",
            role="user",
            organization_id=test_organization["id"],
        )
        user.set_password("TestPass123!")
        db_session.add(user)
        db_session.commit()

        db_session.add(UserPermission(user_id=user.id, feature="items"))
        db_session.commit()

        user_dict = user.to_dict()

        assert user_dict["permissions"] == ["items"]

    def test_user_to_dict_permissions_empty_without_grants(self, db_session, test_organization):
        """Test user serialization returns an empty list, not None, when no grants exist."""
        user = User(
            username="nopermuser",
            email="nopermuser@example.com",
            role="user",
            organization_id=test_organization["id"],
        )
        user.set_password("TestPass123!")
        db_session.add(user)
        db_session.commit()

        assert user.to_dict()["permissions"] == []

    def test_user_to_dict_permissions_not_expanded_for_admin(self, db_session, test_organization):
        """Test that admin role does NOT synthesize a full permissions list — the
        admin bypass stays a separate, hardcoded check, never materialized as data
        (see permission-model.md's "Why 'layered' and not a full replacement")."""
        user = User(
            username="adminuser",
            email="adminuser@example.com",
            role="admin",
            organization_id=test_organization["id"],
        )
        user.set_password("TestPass123!")
        db_session.add(user)
        db_session.commit()

        assert user.to_dict()["permissions"] == []


class TestGetCurrency:
    """Test cases for User.get_currency."""

    def test_returns_the_users_organization_currency(self, app):
        """Returns the linked Organization's currency."""
        with app.app_context():
            org = Organization(name="Test Org", slug="test-org-user-currency", currency="CHF")
            db.session.add(org)
            db.session.flush()
            user = User(organization_id=org.id, username="u", email="u@example.com")
            user.set_password("Password123!")
            db.session.add(user)
            db.session.commit()
            try:
                assert user.get_currency() == "CHF"
            finally:
                db.session.delete(user)
                db.session.delete(org)
                db.session.commit()
