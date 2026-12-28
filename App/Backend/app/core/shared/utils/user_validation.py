"""User input validation and sanitization utilities."""

import re
import unicodedata

from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.sanitization import sanitize_string

# bcrypt only reads the first 72 bytes of a password, and bcrypt >= 5 raises
# ValueError for anything longer instead of silently truncating it.
BCRYPT_MAX_PASSWORD_BYTES = 72


def exceeds_bcrypt_limit(password: str) -> bool:
    """Return True if ``password`` is longer than bcrypt can hash (72 UTF-8 bytes)."""
    return len(password.encode("utf-8")) > BCRYPT_MAX_PASSWORD_BYTES


def normalize_email(email: str) -> str:
    """Normalise an email for storage and lookup: strip surrounding whitespace, lowercase."""
    return email.strip().lower()


def validate_phone(phone: str) -> None:
    """Validate a phone number format.

    Accepts formats:
    - +49 123 4567890
    - 0123 4567890
    - +49 (123) 4567890
    - +49123456789

    Args:
        phone: The phone number to validate.

    Raises:
        ValueError: If the phone number format is invalid.
    """
    pattern = r"^(\+49|0)[0-9 ()-]{8,}$"
    if not re.match(pattern, phone):
        raise ValueError("Invalid phone number format")


def validate_username(username: str) -> str:
    """Validate and normalise a username; every user-create path uses this.

    Rules:
    - NFKC-normalised first, so full-width and other compatibility look-alikes
      fold to their ASCII letters (audit F-13)
    - 3-50 characters
    - Only ASCII letters, digits, underscore, hyphen and dot, which rejects
      homoglyphs such as a Cyrillic "а" and invisible characters
    - Must start with a letter or digit
    - Normalised to lowercase

    Args:
        username: Username to validate.

    Returns:
        Validated username (normalised to lowercase).

    Raises:
        ValidationError: ``user.username_too_long``, ``user.username_too_short``
            or ``user.username_invalid`` (a ``ValueError`` subclass).
    """
    if not isinstance(username, str):
        raise ValidationError("Username must be a string", error_code="user.username_invalid")
    username = unicodedata.normalize("NFKC", username).strip()
    if len(username) > 50:
        raise ValidationError("Username must not exceed 50 characters", error_code="user.username_too_long")

    username = sanitize_string(username, max_length=50)

    if len(username) < 3:
        raise ValidationError("Username must be at least 3 characters long", error_code="user.username_too_short")

    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", username):
        if username and not username[0].isalnum():
            raise ValidationError("Username must start with an alphanumeric character", error_code="user.username_invalid")
        raise ValidationError(
            "Only alphanumeric characters, underscore, hyphen, and dot are allowed",
            error_code="user.username_invalid",
        )

    return username.lower()


def validate_email(email: str) -> str:
    """Validate and sanitize email address.

    Rules:
    - Must be a valid email format.
    - Maximum 255 characters.
    - Normalized to lowercase.

    Args:
        email: Email address to validate.

    Returns:
        Validated email address (lowercase).

    Raises:
        ValueError: If email is invalid.
    """
    if not isinstance(email, str):
        raise TypeError("email must be str")

    email = normalize_email(email)
    if len(email) > 255:
        raise ValueError("Email must not exceed 255 characters")

    email = sanitize_string(email, max_length=255)

    if len(email) == 0:
        raise ValueError("Email cannot be empty")

    email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    if not re.match(email_pattern, email):
        raise ValueError("Must be a valid email address")

    return email


def validate_password_strength(password: str) -> bool:
    """Validate password strength.

    Rules:
    - At least 8 characters.
    - At most 72 UTF-8 bytes (bcrypt's limit; umlauts count as two bytes).
    - At least one uppercase letter.
    - At least one lowercase letter.
    - At least one digit.
    - At least one special character.

    Args:
        password: Password to validate.

    Returns:
        True if password is strong enough.

    Raises:
        ValidationError: ``user.password_too_long`` if it exceeds 72 bytes,
            ``user.password_too_weak`` if it is weak (a ``ValueError`` subclass,
            so existing ``except ValueError`` callers still work).
    """
    if len(password) < 8:
        raise ValidationError("Password must be at least 8 characters long", error_code="user.password_too_weak")

    if exceeds_bcrypt_limit(password):
        raise ValidationError("Password must not exceed 72 bytes", error_code="user.password_too_long")

    if not re.search(r"[A-Z]", password):
        raise ValidationError("Password must contain at least one uppercase letter", error_code="user.password_too_weak")

    if not re.search(r"[a-z]", password):
        raise ValidationError("Password must contain at least one lowercase letter", error_code="user.password_too_weak")

    if not re.search(r"\d", password):
        raise ValidationError("Password must contain at least one digit", error_code="user.password_too_weak")

    if not re.search(r'[!@#$%^&*()_\-+=\[\]{};\':"\\|,.<>\/?]', password):
        raise ValidationError("Password must contain at least one special character", error_code="user.password_too_weak")

    return True
