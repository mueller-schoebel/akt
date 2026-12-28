"""
Tests for user service business logic.

Tests cover:
- User creation and management
- Password updates
- User retrieval and validation
- Error handling and edge cases
"""

import pytest

from app import db
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_queries import UserQueries
from app.features.membership.auth.domain.user_service import UserService


class TestUserService:
    """Test cases for UserService business logic."""

    def test_create_user_success(self, app, test_organization):
        """Test successful user creation."""
        with app.app_context():
            user_data = {
                "username": "testuser",
                "email": "test@example.com",
                "password": "TestPass123!",
                "role": "user",
                "organization_id": test_organization["id"],
            }

            user = UserService.create_user(**user_data)

            assert user.id is not None
            assert user.username == "testuser"
            assert user.email == "test@example.com"
            assert user.role == "user"
            assert user.check_password("TestPass123!")

    def test_create_user_duplicate_username(self, app, test_user):
        """Test creating user with existing username in the same org."""
        with (
            app.app_context(),
            pytest.raises(ValueError, match=r"Username 'testuser' already exists"),
        ):
            UserService.create_user(
                username="testuser",  # Already exists in this org
                email="different@example.com",
                password="TestPass123!",
                organization_id=test_user["organization_id"],
            )

    def test_create_user_duplicate_email(self, app, test_user):
        """Test creating user with existing email in the same org."""
        with (
            app.app_context(),
            pytest.raises(
                ValueError, match=r"Email 'testuser@example.com' already exists"
            ),
        ):
            UserService.create_user(
                username="differentuser",
                email="testuser@example.com",  # Already exists in this org
                password="TestPass123!",
                organization_id=test_user["organization_id"],
            )

    def test_create_user_same_username_different_org_allowed(
        self, app, test_user, test_organization
    ):
        """Test that the same username is allowed in a different organization."""
        from app import db
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        with app.app_context():
            other_org = Organization(name="Other Org", slug="other-org")
            db.session.add(other_org)
            db.session.commit()

            user = UserService.create_user(
                username="testuser",  # Same as test_user, different org
                email="testuser-other-org@example.com",
                password="TestPass123!",
                organization_id=other_org.id,
            )

            assert user.id != test_user["id"]
            assert user.username == "testuser"

    def test_create_user_invalid_username(self, app, test_organization):
        """Test creating user with invalid username."""
        with app.app_context(), pytest.raises(ValueError):
            UserService.create_user(
                username="us",  # Too short
                email="test@example.com",
                password="TestPass123!",
                organization_id=test_organization["id"],
            )

    def test_create_user_invalid_email(self, app, test_organization):
        """Test creating user with invalid email."""
        with app.app_context(), pytest.raises(ValueError):
            UserService.create_user(
                username="testuser",
                email="invalid-email",
                password="TestPass123!",
                organization_id=test_organization["id"],
            )

    def test_create_user_weak_password(self, app, test_organization):
        """Test creating user with weak password."""
        with app.app_context(), pytest.raises(ValueError):
            UserService.create_user(
                username="testuser",
                email="test@example.com",
                password="weak",  # Too weak
                organization_id=test_organization["id"],
            )

    def test_get_user_by_id_success(self, app, test_user):
        """Test getting user by ID."""
        with app.app_context():
            user = UserQueries.get_user_by_id(test_user["id"])

            assert user is not None
            assert user.id == test_user["id"]
            assert user.username == test_user["username"]

    def test_get_user_by_id_not_found(self, app):
        """Test getting non-existent user by ID."""
        with app.app_context():
            user = UserQueries.get_user_by_id(99999)

            assert user is None

    def test_get_user_by_username_success(self, app, test_user):
        """Test getting user by username."""
        with app.app_context():
            user = UserQueries.get_user_by_username(test_user["username"])

            assert user is not None
            assert user.username == test_user["username"]

    def test_get_user_by_username_not_found(self, app):
        """Test getting non-existent user by username."""
        with app.app_context():
            user = UserQueries.get_user_by_username("nonexistent")

            assert user is None

    def test_get_user_by_email_success(self, app, test_user):
        """Test getting user by email."""
        with app.app_context():
            user = UserQueries.get_user_by_email(test_user["email"])

            assert user is not None
            assert user.email == test_user["email"]

    def test_get_user_by_email_not_found(self, app):
        """Test getting non-existent user by email."""
        with app.app_context():
            user = UserQueries.get_user_by_email("nonexistent@example.com")

            assert user is None

    def test_update_password_success(self, app, test_user):
        """Test successful password update."""
        with app.app_context():
            new_password = "NewSecurePass123!"

            UserService.update_password(test_user["id"], new_password)

            # Verify password was updated
            from app import db

            updated_user = db.session.get(User, test_user["id"])
            assert updated_user.check_password(new_password)
            assert not updated_user.check_password("TestPass123!")

    def test_update_password_user_not_found(self, app):
        """Test updating password for non-existent user."""
        with (
            app.app_context(),
            pytest.raises(ValueError, match=r"User with id 99999 not found"),
        ):
            UserService.update_password(99999, "NewPass123!")

    def test_update_password_weak_password(self, app, test_user):
        """Test updating to weak password."""
        with app.app_context(), pytest.raises(ValueError):
            UserService.update_password(test_user["id"], "weak")

    def test_update_user_success(self, app, test_user):
        """Test successful user update."""
        with app.app_context():
            update_data = {"email": "updated@example.com", "role": "admin"}

            updated_user = UserService.update_user(test_user["id"], **update_data)

            assert updated_user.email == "updated@example.com"
            assert updated_user.role == "admin"

    def test_update_user_not_found(self, app):
        """Test updating non-existent user."""
        with app.app_context(), pytest.raises(ValueError, match="User not found"):
            UserService.update_user(99999, email="test@example.com")

    def test_update_user_duplicate_email(self, app, test_user):
        """Test updating user with email that already exists in the same org."""
        with app.app_context():
            # Create another user in the same org as test_user
            UserService.create_user(
                username="otheruser",
                email="other@example.com",
                password="OtherPass123!",
                organization_id=test_user["organization_id"],
            )

            # Try to update test_user with other_user's email
            with pytest.raises(ValueError, match=r"Failed to update user"):
                UserService.update_user(test_user["id"], email="other@example.com")

    def test_delete_user_success(self, app, test_user):
        """Test successful user deletion."""
        with app.app_context():
            result = UserService.delete_user(test_user["id"])

            assert result is True

            # Verify user was deleted
            from app import db

            deleted_user = db.session.get(User, test_user["id"])
            assert deleted_user is None

    def test_delete_user_not_found(self, app):
        """Test deleting non-existent user."""
        with app.app_context(), pytest.raises(ValueError, match="User not found"):
            UserService.delete_user(99999)

    def test_get_all_users_pagination(self, app, test_user):
        """Test getting all users with pagination."""
        with app.app_context():
            # Create additional users in the same org
            for i in range(5):
                UserService.create_user(
                    username=f"user{i}",
                    email=f"user{i}@example.com",
                    password="TestPass123!",
                    organization_id=test_user["organization_id"],
                )

            # Test pagination
            users_page1, _ = UserQueries.get_all_users(page=1, per_page=3)
            users_page2, _ = UserQueries.get_all_users(page=2, per_page=3)

            assert len(users_page1) == 3
            assert len(users_page2) == 3  # 6 total users (including test_user)

    def test_get_all_users_search(self, app, test_user):
        """Test searching users."""
        with app.app_context():
            # Create users with searchable names
            UserService.create_user(
                username="john_doe",
                email="john@example.com",
                password="TestPass123!",
                organization_id=test_user["organization_id"],
            )
            UserService.create_user(
                username="jane_smith",
                email="jane@example.com",
                password="TestPass123!",
                organization_id=test_user["organization_id"],
            )

            # Search by username
            results, _ = UserQueries.get_all_users(search="john")
            assert len(results) == 1
            assert results[0].username == "john_doe"

            # Search by email
            results, _ = UserQueries.get_all_users(search="jane@example.com")
            assert len(results) == 1
            assert results[0].email == "jane@example.com"


class TestUpdateWithoutCommit:
    """``commit=False`` leaves the transaction to the caller (#867): a rollback undoes the change."""

    @staticmethod
    def _reloaded(user_id):
        db.session.expire_all()
        return db.session.get(User, user_id)

    def test_update_user_without_commit_is_rolled_back(self, app, test_user):
        user = UserService.update_user(test_user["id"], commit=False, email="pending@example.com")
        assert user.email == "pending@example.com"

        db.session.rollback()

        assert self._reloaded(test_user["id"]).email == test_user["email"]

    def test_update_password_without_commit_is_rolled_back(self, app, test_user):
        version_before = self._reloaded(test_user["id"]).token_version
        UserService.update_password(test_user["id"], "PendingPass123!", commit=False)

        db.session.rollback()

        user = self._reloaded(test_user["id"])
        assert user.check_password("TestPass123!")
        assert user.token_version == version_before
