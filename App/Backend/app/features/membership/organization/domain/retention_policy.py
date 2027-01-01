"""Retention policy for customer and donor personal data (AT-208).

The retention period is counted in months after the end of a person's last
active season (31 December of the last tombola year they appear in). Each
organization may override the platform default; ``0`` means "never
anonymize" and ``None`` on the organization means "use the platform default".
"""

from datetime import date

from app.core.shared.exceptions import ValidationError
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.organization_model import Organization

RETENTION_MIN_MONTHS = 12
RETENTION_MAX_MONTHS = 120
RETENTION_UNLIMITED = 0

DEFAULT_CUSTOMER_RETENTION_MONTHS = 36
DEFAULT_DONOR_RETENTION_MONTHS = 72

CUSTOMER_DEFAULT_KEY = "retention_default_customer_months"
DONOR_DEFAULT_KEY = "retention_default_donor_months"


def validate_months(value: object, field: str) -> int:
    """Validate a retention period.

    Args:
        value: The candidate value from a request body.
        field: ``"customer"`` or ``"donor"``; selects the error code.

    Returns:
        The validated value: ``0`` (unlimited) or 12..120 months.

    Raises:
        ValidationError: If the value is not an int, or neither ``0`` nor
            within the allowed range (``retention.<field>_months_invalid``).
    """
    if field == "customer":
        code = "retention.customer_months_invalid"
    else:
        code = "retention.donor_months_invalid"
    if (
        not isinstance(value, int)
        or isinstance(value, bool)
        or not (
            value == RETENTION_UNLIMITED
            or RETENTION_MIN_MONTHS <= value <= RETENTION_MAX_MONTHS
        )
    ):
        raise ValidationError(  # noqa: TRY003
            f"'{field}' retention must be 0 (unlimited) or between "
            f"{RETENTION_MIN_MONTHS} and {RETENTION_MAX_MONTHS} months",
            error_code=code,
        )
    return value


def platform_defaults() -> tuple[int, int]:
    """Return the platform-wide (customer, donor) defaults from app_settings."""
    return (
        AppSetting.get_int(CUSTOMER_DEFAULT_KEY, DEFAULT_CUSTOMER_RETENTION_MONTHS),
        AppSetting.get_int(DONOR_DEFAULT_KEY, DEFAULT_DONOR_RETENTION_MONTHS),
    )


def effective_months(organization: Organization) -> tuple[int, int]:
    """Return the (customer, donor) retention in force for an organization.

    Args:
        organization: The organization whose override (if any) applies.

    Returns:
        The organization's own values, falling back per field to the
        platform default when the override is ``None``.
    """
    default_customer, default_donor = platform_defaults()
    customer = organization.customer_retention_months
    donor = organization.donor_retention_months
    return (
        default_customer if customer is None else customer,
        default_donor if donor is None else donor,
    )


def is_shortened(old: int, new: int) -> bool:
    """Tell whether a new retention period is shorter than the old one.

    Args:
        old: Months in force; ``0`` means never.
        new: Candidate months; ``0`` means never, so it is the longest period.

    Returns:
        True if data would be kept for a shorter time.
    """
    if new == RETENTION_UNLIMITED:
        return False
    return old == RETENTION_UNLIMITED or new < old


def season_end(year: int) -> date:
    """Return the end of a tombola season: 31 December of ``year``."""
    return date(year, 12, 31)


def is_expired(last_activity: date, months: int, today: date) -> bool:
    """Tell whether a retention period has elapsed.

    Args:
        last_activity: Date of the person's last activity.
        months: Retention months; ``0`` never expires.
        today: The reference date.

    Returns:
        True if ``last_activity`` plus ``months`` lies before ``today``.
    """
    if months == RETENTION_UNLIMITED:
        return False
    total = last_activity.year * 12 + (last_activity.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    # Clamp the day (e.g. 31 Dec + 2 months -> end of February).
    day = min(last_activity.day, _days_in_month(year, month))
    return date(year, month, day) < today


def _days_in_month(year: int, month: int) -> int:
    """Return the number of days in a month."""
    if month == 12:
        return 31
    return (date(year, month + 1, 1) - date(year, month, 1)).days
