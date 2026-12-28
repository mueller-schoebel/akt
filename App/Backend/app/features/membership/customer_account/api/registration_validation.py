"""Input validation for the customer-account registration route."""

from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.user_validation import (
    exceeds_bcrypt_limit,
    validate_email,
    validate_password_strength,
)


def validate_registration(email: str, password: str) -> str:
    """Validate a registration's email and password, each with its own error code.

    Args:
        email: The submitted email.
        password: The submitted plaintext password.

    Returns:
        The normalized (stripped, lowercase) email.

    Raises:
        ValidationError: ``user.email_invalid`` for a malformed email (#1011),
            ``customer_account.password_too_long`` for more than 72 bytes
            (bcrypt's limit), ``customer_account.password_too_weak`` for a
            weak password.
    """
    try:
        normalized_email = validate_email(email)
    except (ValueError, TypeError) as exc:
        raise ValidationError(str(exc), error_code="user.email_invalid") from exc
    if exceeds_bcrypt_limit(password):
        raise ValidationError(
            "Password must not exceed 72 bytes",
            error_code="customer_account.password_too_long",
        )
    try:
        validate_password_strength(password)
    except ValueError as exc:
        raise ValidationError(
            str(exc), error_code="customer_account.password_too_weak"
        ) from exc
    return normalized_email
