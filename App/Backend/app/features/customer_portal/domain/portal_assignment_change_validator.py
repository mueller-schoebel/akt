"""Validation helpers for PortalAssignmentService.propose_change (HAP-23) and delivery preferences (HAP-44)."""

from app.core.shared.exceptions import ValidationError
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod

EDITABLE_FIELDS = ("delivery_method", "street", "city", "postal_code")
_MAX_LENGTHS = {"delivery_method": 100, "street": 200, "city": 100, "postal_code": 20}


def extract_submitted_fields(changes: dict) -> dict:
    """Whitelist the editable fields out of a raw request payload.

    Args:
        changes: The raw request payload.

    Returns:
        The subset of `changes` whose keys are in `EDITABLE_FIELDS` and
        whose values are truthy.
    """
    return {field: changes[field] for field in EDITABLE_FIELDS if changes.get(field)}


def validate_submitted_fields(session, year: int, submitted: dict) -> None:
    """Validate a whitelisted change payload before it's persisted.

    Args:
        session: The org-scoped session to check `delivery_method` against.
        year: The assignment's year, for scoping the `DeliveryMethod` lookup.
        submitted: The output of `extract_submitted_fields`.

    Raises:
        ValidationError: If `submitted` is empty
            (`error_code="draw_assignment.no_changes"`), a field exceeds its
            column length (`error_code="draw_assignment.value_too_long"`),
            or `delivery_method` isn't one of the org's configured methods
            for `year` (`error_code="draw_assignment.delivery_method_invalid"`).
    """
    if not submitted:
        raise ValidationError(
            "No recognized field was submitted",
            error_code="draw_assignment.no_changes",
        )
    for field, value in submitted.items():
        if len(str(value)) > _MAX_LENGTHS[field]:
            raise ValidationError(
                f"'{field}' exceeds its maximum length",
                error_code="draw_assignment.value_too_long",
            )
    if "delivery_method" in submitted:
        validate_delivery_method(session, year, submitted["delivery_method"])


def validate_delivery_method(session, year: int, name: str) -> None:
    """Check that `name` is one of the org's delivery methods for `year`.

    An org that never configured any for `year` gets the defaults
    (see `DeliveryMethod.names_for_year`).

    Args:
        session: The org-scoped session to query.
        year: The year the `DeliveryMethod` rows are scoped to.
        name: The delivery method's name.

    Raises:
        ValidationError: If no such delivery method exists
            (`error_code="draw_assignment.delivery_method_invalid"`).
    """
    if name not in DeliveryMethod.names_for_year(session, year):
        raise ValidationError(
            f"'{name}' is not a configured delivery method for {year}",
            error_code="draw_assignment.delivery_method_invalid",
        )
