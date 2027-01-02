"""
Tests for cleanup utility functions.

Tests cover:
- Token blacklist cleanup
- Expired data removal
"""

from datetime import UTC, datetime, timedelta

from app import db
from app.core.shared.utils import cleanup
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist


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
                expires_at=datetime.now(UTC) - timedelta(days=2),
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
