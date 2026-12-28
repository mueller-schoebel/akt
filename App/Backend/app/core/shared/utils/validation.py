"""Input validation and sanitization utilities."""

from typing import Any

from app.core.shared.utils.sanitization import (
    sanitize_html as sanitize_html,  # noqa: F401
)

# Re-export sanitization utilities to maintain backward compatibility
from app.core.shared.utils.sanitization import (
    sanitize_string as sanitize_string,  # noqa: F401
)
from app.core.shared.utils.user_validation import (
    validate_email as validate_email,  # noqa: F401
)
from app.core.shared.utils.user_validation import (
    validate_password_strength as validate_password_strength,  # noqa: F401
)

# Re-export user validation utilities to maintain backward compatibility
from app.core.shared.utils.user_validation import (
    validate_phone as validate_phone,  # noqa: F401
)
from app.core.shared.utils.user_validation import (
    validate_username as validate_username,  # noqa: F401
)


def validate_text_input(
    value: str, field_name: str, min_length: int = 1, max_length: int = 1000
) -> str:
    """Validate and sanitize general text input.

    Args:
        value: The text to validate.
        field_name: Name of the field (for error messages).
        min_length: Minimum allowed length.
        max_length: Maximum allowed length.

    Returns:
        Sanitized text.

    Raises:
        ValueError: If validation fails.
    """
    if not isinstance(value, str):
        raise TypeError(f"{field_name} must be str")

    sanitized = sanitize_string(value, max_length=max_length)

    if len(sanitized) < min_length:
        raise ValueError(f"{field_name} must be at least {min_length} characters long")

    if len(sanitized) > max_length:
        raise ValueError(f"{field_name} must not exceed {max_length} characters")

    return sanitized


def validate_integer(
    value: Any, field_name: str, min_val: int | None = None, max_val: int | None = None
) -> int:
    """Validate integer input.

    Args:
        value: The value to validate.
        field_name: Name of the field (for error messages).
        min_val: Minimum allowed value.
        max_val: Maximum allowed value.

    Returns:
        Validated integer.

    Raises:
        ValueError: If validation fails.
    """
    try:
        int_value = int(value)
    except (ValueError, TypeError) as e:
        raise ValueError(f"{field_name} must be a valid integer") from e

    if min_val is not None and int_value < min_val:
        raise ValueError(f"{field_name} must be at least {min_val}")

    if max_val is not None and int_value > max_val:
        raise ValueError(f"{field_name} must not exceed {max_val}")

    return int_value
