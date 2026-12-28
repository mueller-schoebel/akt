"""Input validation for the winning-number claim route (moved out of ``routes.py``, #1076)."""

import uuid

from app.core.shared.exceptions import ValidationError


def validate_claim(data: dict) -> tuple[uuid.UUID, int]:
    """Validate a claim body's ``claim_secret`` and ``winning_number``, each with its own error code.

    Args:
        data: The request's JSON body.

    Returns:
        The parsed claim secret and the expected winning number.

    Raises:
        ValidationError: ``winning_number.invalid_claim_secret`` if the secret is
            not a UUID, ``winning_number.number_required`` if the number is
            missing or not a positive integer.
    """
    try:
        claim_secret = uuid.UUID(data.get("claim_secret", ""))
    except (ValueError, AttributeError) as exc:
        raise ValidationError(
            "claim_secret must be a valid UUID",
            error_code="winning_number.invalid_claim_secret",
        ) from exc

    raw_number = data.get("winning_number")
    if not isinstance(raw_number, int) or isinstance(raw_number, bool) or raw_number <= 0:
        raise ValidationError(
            "winning_number is required and must be a positive integer",
            error_code="winning_number.number_required",
        )
    return claim_secret, raw_number
