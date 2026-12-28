"""
Tests for token blacklist model.

Tests cover:
- Token blacklist creation and validation
- Token expiration logic
- Database constraints
- Token revocation functionality
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app import db
from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist


class TestTokenBlacklistModel:
    """Test cases for TokenBlacklist model."""

    def test_create_token_blacklist_success(self, app, test_user):
        """Test successful token blacklist creation."""
        with app.app_context():
            expires_at = datetime.now(UTC) + timedelta(hours=1)

            token = TokenBlacklist(
                jti="test_jti_123",
                token_type="access",
                user_id=test_user["id"],
                expires_at=expires_at,
            )

            db.session.add(token)
            db.session.commit()

            assert token.id is not None
            assert token.jti == "test_jti_123"
            assert token.token_type == "access"
            assert token.user_id == test_user["id"]
            assert token.expires_at.replace(tzinfo=None) == expires_at.replace(
                tzinfo=None
            )
            assert token.revoked_at is not None

    def test_token_blacklist_to_dict(self, app, test_user):
        """Test token blacklist serialization."""
        with app.app_context():
            expires_at = datetime.now(UTC) + timedelta(hours=1)

            token = TokenBlacklist(
                jti="test_jti_dict_123",
                token_type="access",
                user_id=test_user["id"],
                expires_at=expires_at,
            )

            db.session.add(token)
            db.session.commit()

            token_dict = token.to_dict()

            assert token_dict["id"] == token.id
            assert token_dict["jti"] == "test_jti_dict_123"
            assert token_dict["expires_at"] is not None
            assert token_dict["revoked_at"] is not None

    def test_token_blacklist_is_expired_false(self, app, test_user):
        """Test that valid token is not expired."""
        with app.app_context():
            future_time = datetime.now(UTC) + timedelta(hours=1)

            token = TokenBlacklist(
                jti="valid_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=future_time,
            )

            assert not token.is_expired()

    def test_token_blacklist_is_expired_true(self, app, test_user):
        """Test that expired token is marked as expired."""
        with app.app_context():
            past_time = datetime.now(UTC) - timedelta(hours=1)

            token = TokenBlacklist(
                jti="expired_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=past_time,
            )

            assert token.is_expired()

    def test_token_blacklist_is_expired_exactly_now(self, app, test_user):
        """Test token expiration at exact current time."""
        with app.app_context():
            now = datetime.now(UTC)

            token = TokenBlacklist(
                jti="now_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=now,
            )

            # Should be expired at exact expiration time
            assert token.is_expired()

    def test_token_blacklist_repr(self, app, test_user):
        """Test token blacklist string representation."""
        with app.app_context():
            expires_at = datetime.now(UTC) + timedelta(hours=1)

            token = TokenBlacklist(
                jti="test_jti_123",
                token_type="access",
                user_id=test_user["id"],
                expires_at=expires_at,
            )

            repr_str = repr(token)
            assert "TokenBlacklist" in repr_str
            assert "test_jti_123" in repr_str

    def test_token_blacklist_unique_jti_constraint(self, app, test_user):
        """Test that JTI must be unique."""
        with app.app_context():
            expires_at = datetime.now(UTC) + timedelta(hours=1)

            # Create first token
            token1 = TokenBlacklist(
                jti="duplicate_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=expires_at,
            )
            db.session.add(token1)
            db.session.commit()

            # Try to create second token with same JTI
            token2 = TokenBlacklist(
                jti="duplicate_jti",  # Same JTI
                token_type="access",
                user_id=test_user["id"],
                expires_at=expires_at,
            )
            db.session.add(token2)

            with pytest.raises(IntegrityError):
                db.session.commit()

    def test_token_blacklist_expires_at_required(self, app, test_user):
        """Test that expires_at is required."""
        with app.app_context():
            token = TokenBlacklist(
                jti="test_jti",
                token_type="access",
                user_id=test_user["id"],
                # expires_at is missing
            )

            db.session.add(token)

            with pytest.raises(IntegrityError):
                db.session.commit()

    def test_token_blacklist_jti_required(self, app, test_user):
        """Test that jti is required."""
        with app.app_context():
            expires_at = datetime.now(UTC) + timedelta(hours=1)

            token = TokenBlacklist(
                expires_at=expires_at
                # jti is missing
            )

            db.session.add(token)

            with pytest.raises(IntegrityError):
                db.session.commit()

    def test_token_blacklist_revoked_at_auto_set(self, app, test_user):
        """Test that revoked_at is automatically set."""
        with app.app_context():
            expires_at = datetime.now(UTC) + timedelta(hours=1)

            token = TokenBlacklist(
                jti="auto_created_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=expires_at,
            )

            db.session.add(token)
            db.session.commit()

            assert token.revoked_at is not None
            assert isinstance(token.revoked_at, datetime)

    def test_token_blacklist_expiration_logic_edge_cases(self, app, test_user):
        """Test edge cases in expiration logic."""
        with app.app_context():
            # Test with very short expiration (1 second)
            almost_expired = datetime.now(UTC) + timedelta(seconds=1)

            token = TokenBlacklist(
                jti="almost_expired_jti",
                token_type="access",
                user_id=test_user["id"],
                expires_at=almost_expired,
            )

            # Should not be expired yet
            assert not token.is_expired()

            # Wait a bit and test again (this is a bit flaky in tests)
            # In real scenarios, this would be handled by cleanup jobs

    def test_token_blacklist_multiple_tokens_different_expiration(self, app, test_user):
        """Test multiple tokens with different expiration times."""
        with app.app_context():
            # Create tokens with different expiration times
            expired_time = datetime.now(UTC) - timedelta(hours=1)
            valid_time = datetime.now(UTC) + timedelta(hours=1)
            future_time = datetime.now(UTC) + timedelta(days=1)

            expired_token = TokenBlacklist(
                jti="expired",
                token_type="access",
                user_id=test_user["id"],
                expires_at=expired_time,
            )

            valid_token = TokenBlacklist(
                jti="valid",
                token_type="access",
                user_id=test_user["id"],
                expires_at=valid_time,
            )

            future_token = TokenBlacklist(
                jti="future",
                token_type="access",
                user_id=test_user["id"],
                expires_at=future_time,
            )

            db.session.add(expired_token)
            db.session.add(valid_token)
            db.session.add(future_token)
            db.session.commit()

            # Test expiration status
            assert expired_token.is_expired()
            assert not valid_token.is_expired()
            assert not future_token.is_expired()

    def test_token_blacklist_query_by_expiration(self, app, test_user):
        """Test querying tokens by expiration status."""
        with app.app_context():
            # Create test tokens
            expired_time = datetime.now(UTC) - timedelta(hours=1)
            valid_time = datetime.now(UTC) + timedelta(hours=1)

            expired_token = TokenBlacklist(
                jti="expired_query",
                token_type="access",
                user_id=test_user["id"],
                expires_at=expired_time,
            )

            valid_token = TokenBlacklist(
                jti="valid_query",
                token_type="access",
                user_id=test_user["id"],
                expires_at=valid_time,
            )

            db.session.add(expired_token)
            db.session.add(valid_token)
            db.session.commit()

            # Query expired tokens
            expired_tokens = TokenBlacklist.query.filter(
                TokenBlacklist.expires_at < datetime.now(UTC)
            ).all()

            assert len(expired_tokens) == 1
            assert expired_tokens[0].jti == "expired_query"

            # Query valid tokens
            valid_tokens = TokenBlacklist.query.filter(
                TokenBlacklist.expires_at >= datetime.now(UTC)
            ).all()

            assert len(valid_tokens) == 1
            assert valid_tokens[0].jti == "valid_query"
