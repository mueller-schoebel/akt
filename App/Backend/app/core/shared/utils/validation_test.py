"""
Tests for input validation utilities.

Tests cover:
- Username validation
- Email validation
- Password strength validation
- Edge cases and security
"""

import pytest

from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.user_validation import normalize_email
from app.core.shared.utils.validation import (
    validate_email,
    validate_password_strength,
    validate_username,
)


class TestUsernameValidation:
    """Test cases for username validation."""

    def test_valid_usernames(self):
        """Test valid username formats."""
        valid_usernames = [
            "user123",
            "test_user",
            "user-name",
            "user.name",
            "a" * 50,  # Max length
            "user",  # Min length (3)
        ]

        for username in valid_usernames:
            result = validate_username(username)
            assert result == username

    def test_username_too_short(self):
        """Test username that is too short."""
        with pytest.raises(ValueError, match="at least 3 characters"):
            validate_username("ab")

    def test_username_too_long(self):
        """Test username that is too long."""
        with pytest.raises(ValueError, match="not exceed 50 characters"):
            validate_username("a" * 51)

    def test_username_invalid_characters(self):
        """Test username with invalid characters."""
        invalid_usernames = [
            "user@name",
            "user name",
            "user#123",
            "user$",
            "user!",
            "user%",
        ]

        for username in invalid_usernames:
            with pytest.raises(ValueError, match="Only alphanumeric"):
                validate_username(username)

    def test_username_must_start_with_alphanumeric(self):
        """Test username must start with alphanumeric character."""
        invalid_usernames = [
            "_username",
            "-username",
            ".username",
        ]

        for username in invalid_usernames:
            with pytest.raises(ValueError, match="must start"):
                validate_username(username)

    def test_username_strips_whitespace(self):
        """Test that whitespace is stripped from username."""
        result = validate_username("  username  ")
        assert result == "username"

    def test_username_empty_string(self):
        """Test empty username."""
        with pytest.raises(ValueError):
            validate_username("")

    def test_username_none(self):
        """Test None as username."""
        with pytest.raises((ValueError, TypeError)):
            validate_username(None)


class TestEmailValidation:
    """Test cases for email validation."""

    def test_valid_emails(self):
        """Test valid email formats."""
        valid_emails = [
            "user@example.com",
            "test.user@example.com",
            "user+tag@mail.example.org",
            "user123@subdomain.example.com",
            "a@example.com",
        ]

        for email in valid_emails:
            result = validate_email(email)
            assert result.lower() == email.lower()

    def test_email_too_long(self):
        """Test email that exceeds max length."""
        long_email = "a" * 250 + "@example.com"
        with pytest.raises(ValueError, match="not exceed 255 characters"):
            validate_email(long_email)

    def test_invalid_email_formats(self):
        """Test invalid email formats."""
        invalid_emails = [
            "notanemail",
            "@example.com",
            "user@",
            "user @example.com",
            "user@example",
            "user@@example.com",
        ]

        for email in invalid_emails:
            with pytest.raises(ValueError, match="valid email"):
                validate_email(email)

    def test_email_normalizes_to_lowercase(self):
        """Test that email is normalized to lowercase."""
        result = validate_email("User@Example.COM")
        assert result == "user@example.com"

    def test_email_strips_whitespace(self):
        """Test that whitespace is stripped from email."""
        result = validate_email("  user@example.com  ")
        assert result == "user@example.com"

    def test_normalize_email_strips_and_lowercases(self):
        """Login and registration share one normalisation (#1002 review)."""
        assert normalize_email("  Buyer@Example.COM \t") == "buyer@example.com"

    def test_email_empty_string(self):
        """Test empty email."""
        with pytest.raises(ValueError):
            validate_email("")

    def test_email_none(self):
        """Test None as email."""
        with pytest.raises((ValueError, TypeError)):
            validate_email(None)


class TestPasswordStrengthValidation:
    """Test cases for password strength validation."""

    @pytest.mark.parametrize("password", ["Short1!", "nouppercase1!", "NoDigits!!", "NoSpecial123"])
    def test_weak_password_carries_error_code(self, password):
        """A weak password is a ValidationError with a stable code, not a bare ValueError (F-9)."""
        with pytest.raises(ValidationError) as exc_info:
            validate_password_strength(password)
        assert exc_info.value.error_code == "user.password_too_weak"

    def test_valid_strong_passwords(self):
        """Test valid strong passwords."""
        valid_passwords = [
            "ValidPass123!",
            "Str0ng&Secure",
            "MyP@ssw0rd",
            "C0mplex!ty",
            "a" * 8 + "A1!",  # Exactly 8 chars with all requirements
        ]

        for password in valid_passwords:
            result = validate_password_strength(password)
            assert result is True

    def test_password_too_short(self):
        """Test password that is too short."""
        with pytest.raises(ValueError, match="at least 8 characters"):
            validate_password_strength("Short1!")

    @pytest.mark.parametrize(
        "password",
        [
            "A1!" + "a" * 70,  # 73 ASCII bytes
            "A1!" + "a" * 97,  # 100 ASCII characters
            "A1!a" + "ä" * 40,  # 44 characters, but 84 UTF-8 bytes
        ],
    )
    def test_password_longer_than_bcrypt_limit_is_rejected(self, password):
        """bcrypt (5.x) refuses more than 72 bytes, so such a password must be a clear 400, not a 500."""
        with pytest.raises(ValidationError) as exc_info:
            validate_password_strength(password)
        assert exc_info.value.error_code == "user.password_too_long"

    def test_password_no_uppercase(self):
        """Test password without uppercase letter."""
        with pytest.raises(ValueError, match="uppercase letter"):
            validate_password_strength("nouppercase123!")

    def test_password_no_lowercase(self):
        """Test password without lowercase letter."""
        with pytest.raises(ValueError, match="lowercase letter"):
            validate_password_strength("NOLOWERCASE123!")

    def test_password_no_digit(self):
        """Test password without digit."""
        with pytest.raises(ValueError, match="digit"):
            validate_password_strength("NoDigitHere!")

    def test_password_no_special_character(self):
        """Test password without special character."""
        with pytest.raises(ValueError, match="special character"):
            validate_password_strength("NoSpecialChar123")

    def test_password_with_various_special_chars(self):
        """Test password with different special characters."""
        special_chars = '!@#$%^&*(),.?":{}|<>'

        for char in special_chars:
            password = f"Valid1{char}Pass"
            result = validate_password_strength(password)
            assert result is True

    def test_password_edge_cases(self):
        """Test edge cases for password validation."""
        # Exactly 8 characters with all requirements
        assert validate_password_strength("Aa1!bcde") is True

        # Exactly 72 bytes (bcrypt's limit)
        password_72 = "A1!" + "a" * 69
        assert validate_password_strength(password_72) is True

    def test_password_empty_string(self):
        """Test empty password."""
        with pytest.raises(ValueError):
            validate_password_strength("")

    def test_password_none(self):
        """Test None as password."""
        with pytest.raises((ValueError, TypeError, AttributeError)):
            validate_password_strength(None)
