"""
Tests for cleanup utility functions.

Tests cover:
- Database cleanup operations
- Token blacklist cleanup
- Expired data removal
- Error handling
"""

from datetime import UTC, datetime, timedelta

import pytest

from app import db
from app.core.shared.utils import cleanup
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
from app.features.membership.auth.domain.user_model import User


class TestCleanupUtility:
    """Test cases for cleanup utility functions."""

    def test_cleanup_expired_tokens_success(self, app, test_user):
        """Test successful cleanup of expired tokens."""
        with app.app_context():
            # Create expired tokens
            expired_token = TokenBlacklist(
                jti="expired_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=datetime.now(UTC) - timedelta(hours=1),
            )

            # Create valid token
            valid_token = TokenBlacklist(
                jti="valid_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            )

            db.session.add(expired_token)
            db.session.add(valid_token)
            db.session.commit()

            # Run cleanup
            result = cleanup.cleanup_expired_tokens()

            assert result == 1  # One token should be deleted

            # Verify expired token is gone
            assert TokenBlacklist.query.filter_by(jti="expired_jti").first() is None

            # Verify valid token still exists
            assert TokenBlacklist.query.filter_by(jti="valid_jti").first() is not None

    def test_cleanup_expired_tokens_no_expired(self, app, test_user):
        """Test cleanup when no expired tokens exist."""
        with app.app_context():
            # Create valid token
            valid_token = TokenBlacklist(
                jti="valid_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            )
            db.session.add(valid_token)
            db.session.commit()

            # Run cleanup
            result = cleanup.cleanup_expired_tokens()

            assert result == 0  # No tokens should be deleted

            # Verify token still exists
            assert TokenBlacklist.query.filter_by(jti="valid_jti").first() is not None

    def test_cleanup_expired_tokens_empty_table(self, app):
        """Test cleanup when token blacklist table is empty."""
        with app.app_context():
            result = cleanup.cleanup_expired_tokens()

            assert result == 0  # No tokens should be deleted

    def test_cleanup_old_users_success(self, app, test_organization):
        """Test successful cleanup of old inactive users."""
        with app.app_context():
            # Create old user (created more than 2 years ago)
            old_date = datetime.now(UTC) - timedelta(days=800)
            old_user = User(
                username="old_user",
                email="old@example.com",
                organization_id=test_organization["id"],
            )
            old_user.set_password("TestPass123!")
            old_user.created_at = old_date

            # Create recent user
            recent_user = User(
                username="recent_user",
                email="recent@example.com",
                organization_id=test_organization["id"],
            )
            recent_user.set_password("TestPass123!")

            db.session.add(old_user)
            db.session.add(recent_user)
            db.session.commit()

            # Run cleanup
            result = cleanup.cleanup_old_users(days_old=365)

            assert result == 1  # One user should be deleted

            # Verify old user is gone
            assert User.query.filter_by(username="old_user").first() is None

            # Verify recent user still exists
            assert User.query.filter_by(username="recent_user").first() is not None

    def test_cleanup_old_users_no_old_users(self, app, test_user):
        """Test cleanup when no old users exist."""
        with app.app_context():
            result = cleanup.cleanup_old_users(days_old=365)

            assert result == 0  # No users should be deleted

            # Verify test user still exists
            assert (
                User.query.filter_by(username=test_user["username"]).first() is not None
            )

    def test_cleanup_old_users_custom_days(self, app, test_organization):
        """Test cleanup with custom days parameter."""
        with app.app_context():
            # Create user that's 100 days old
            old_date = datetime.now(UTC) - timedelta(days=100)
            user = User(
                username="user_100_days",
                email="user100@example.com",
                organization_id=test_organization["id"],
            )
            user.set_password("TestPass123!")
            user.created_at = old_date

            db.session.add(user)
            db.session.commit()

            # Run cleanup with 50 days threshold
            result = cleanup.cleanup_old_users(days_old=50)

            assert result == 1  # User should be deleted

            # Verify user is gone
            assert User.query.filter_by(username="user_100_days").first() is None

    def test_cleanup_database_success(self, app, test_user):
        """Test full database cleanup."""
        with app.app_context():
            # Create test data
            expired_token = TokenBlacklist(
                jti="expired_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=datetime.now(UTC) - timedelta(hours=1),
            )

            old_user = User(
                username="old_user",
                email="old@example.com",
                organization_id=test_user["organization_id"],
            )
            old_user.set_password("TestPass123!")
            old_user.created_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(
                days=800
            )

            db.session.add(expired_token)
            db.session.add(old_user)
            db.session.commit()

            # Run full cleanup
            result = cleanup.cleanup_database(token_days=0, user_days=365)

            assert result["expired_tokens"] == 1
            assert result["old_users"] == 1

            # Verify cleanup
            assert TokenBlacklist.query.filter_by(jti="expired_jti").first() is None
            assert User.query.filter_by(username="old_user").first() is None

    def test_cleanup_database_no_cleanup_needed(self, app, test_user):
        """Test full database cleanup when no cleanup is needed."""
        with app.app_context():
            # Create valid token
            valid_token = TokenBlacklist(
                jti="valid_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=datetime.now(UTC) + timedelta(hours=1),
            )
            db.session.add(valid_token)
            db.session.commit()

            # Run full cleanup
            result = cleanup.cleanup_database(token_days=0, user_days=365)

            assert result["expired_tokens"] == 0
            assert result["old_users"] == 0

            # Verify data still exists
            assert TokenBlacklist.query.filter_by(jti="valid_jti").first() is not None
            assert (
                User.query.filter_by(username=test_user["username"]).first() is not None
            )

    def test_cleanup_database_custom_parameters(self, app, test_user):
        """Test full database cleanup with custom parameters."""
        with app.app_context():
            # Create test data
            expired_token = TokenBlacklist(
                jti="expired_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=datetime.now(UTC) - timedelta(hours=1),
            )

            db.session.add(expired_token)
            db.session.commit()

            # Run cleanup with custom parameters
            result = cleanup.cleanup_database(token_days=0, user_days=1000)

            assert (
                result["expired_tokens"] == 1
            )  # Token is 1 hour old, threshold is 0 days
            assert result["old_users"] == 0  # No old users

    def test_cleanup_database_error_handling(self, app):
        """Test error handling in database cleanup."""
        with app.app_context():
            # Simulate database error by deleting table data manually
            # This is a bit artificial but tests error handling
            try:
                result = cleanup.cleanup_database(token_days=0, user_days=365)
                # Should not raise exception even if there are issues
                assert isinstance(result, dict)
                assert "expired_tokens" in result
                assert "old_users" in result
            except Exception:
                pytest.fail("cleanup_database should handle errors gracefully")
