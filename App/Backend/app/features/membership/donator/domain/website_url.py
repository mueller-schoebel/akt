"""Validation of a donor's ``website_url`` (F-15 of the 2026-12-05 security audit).

The URL is rendered as a link in the admin UI, so only ``http``/``https`` are
stored. ``javascript:``, ``data:`` and every other scheme are refused, as are
URLs without a scheme, without a host, or with credentials.
"""

from urllib.parse import urlsplit, urlunsplit

from app.core.shared.exceptions import ValidationError

ALLOWED_SCHEMES = frozenset({"http", "https"})
MAX_WEBSITE_URL_LENGTH = 255


def normalize_website_url(value: str) -> str | None:
    """Return the stored form of a donor website URL, or None for a blank value.

    Args:
        value: The URL as submitted. A blank string clears the field.

    Returns:
        The URL with surrounding blanks removed and scheme and host lowercased,
        or None if ``value`` is blank.

    Raises:
        ValidationError: ``donator.website_url_invalid`` if it is not an
            absolute http(s) URL with a host and without credentials, is
            malformed, or is longer than 255 characters.
    """
    url = value.strip()
    if not url:
        return None
    if any(char.isspace() or ord(char) < 32 for char in url):
        raise ValidationError("Website URL must not contain blanks", error_code="donator.website_url_invalid")
    try:
        parts = urlsplit(url)
        _ = parts.port  # raises ValueError for a non-numeric or out-of-range port
    except ValueError as exc:  # e.g. an unclosed IPv6 bracket
        raise ValidationError("Website URL is malformed", error_code="donator.website_url_invalid") from exc
    if parts.scheme.lower() not in ALLOWED_SCHEMES or not parts.hostname:
        raise ValidationError("Website URL must be an http(s) URL", error_code="donator.website_url_invalid")
    if "@" in parts.netloc:
        raise ValidationError("Website URL must not contain credentials", error_code="donator.website_url_invalid")
    normalized = urlunsplit(parts._replace(scheme=parts.scheme.lower(), netloc=parts.netloc.lower()))
    if len(normalized) > MAX_WEBSITE_URL_LENGTH:  # Donator.website_url is String(255)
        raise ValidationError("Website URL is too long", error_code="donator.website_url_invalid")
    return normalized
