"""String and HTML sanitization utilities."""

from typing import cast

import bleach


def sanitize_string(value: str, max_length: int | None = None) -> str:
    """Sanitize string input by removing potentially harmful characters.

    Args:
        value: The string to sanitize.
        max_length: Optional maximum length.

    Returns:
        Sanitized string.
    """
    if not isinstance(value, str):
        raise TypeError("value must be str")

    # Remove leading/trailing whitespace
    sanitized = value.strip()

    # Remove null bytes
    sanitized = sanitized.replace("\x00", "")

    # Remove control characters except newlines and tabs
    sanitized = "".join(
        char for char in sanitized if ord(char) >= 32 or char in "\n\r\t"
    )

    # Apply max length if specified
    if max_length and len(sanitized) > max_length:
        sanitized = sanitized[:max_length]

    return sanitized


def sanitize_html(value: str, allowed_tags: list | None = None) -> str:
    """Sanitize HTML content to prevent XSS attacks.

    Args:
        value: HTML string to sanitize.
        allowed_tags: List of allowed HTML tags (default: empty list).

    Returns:
        Sanitized HTML string.
    """
    if allowed_tags is None:
        allowed_tags = []

    return cast(str, bleach.clean(value, tags=allowed_tags, attributes={}, strip=True))
