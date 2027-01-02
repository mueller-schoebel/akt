"""Tests for the retention policy helpers (AT-208)."""

from datetime import date

import pytest

from app.core.shared.exceptions import ValidationError
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.retention_policy import (
    CUSTOMER_DEFAULT_KEY,
    DEFAULT_CUSTOMER_RETENTION_MONTHS,
    DEFAULT_DONOR_RETENTION_MONTHS,
    effective_months,
    is_expired,
    is_shortened,
    platform_defaults,
    validate_months,
)


class TestValidateMonths:
    """validate_months accepts 0 and 12..120 only."""

    @pytest.mark.parametrize("value", [0, 12, 36, 120])
    def test_accepts_valid(self, value):
        """Unlimited and in-range values pass through."""
        assert validate_months(value, "customer") == value

    @pytest.mark.parametrize("value", [-1, 1, 11, 121, "36", None, True, 1.5])
    def test_rejects_invalid(self, value):
        """Everything else raises with the field's error code."""
        with pytest.raises(ValidationError) as exc:
            validate_months(value, "donor")
        assert exc.value.error_code == "retention.donor_months_invalid"


class TestIsExpired:
    """is_expired adds whole months to the last activity."""

    def test_not_expired_on_the_boundary_day(self):
        """Exactly N months later is not yet expired."""
        assert not is_expired(date(2023, 12, 31), 36, date(2026, 12, 31))

    def test_expired_the_day_after(self):
        """One day past the period is expired."""
        assert is_expired(date(2023, 12, 31), 36, date(2027, 1, 1))

    def test_unlimited_never_expires(self):
        """0 months never expires."""
        assert not is_expired(date(1990, 1, 1), 0, date(2099, 1, 1))

    def test_month_end_is_clamped(self):
        """31 Dec + 14 months lands on the last day of February."""
        assert not is_expired(date(2024, 12, 31), 14, date(2026, 2, 28))
        assert is_expired(date(2024, 12, 31), 14, date(2026, 3, 1))


class TestIsShortened:
    """is_shortened treats 0 as longer than any period."""

    @pytest.mark.parametrize(
        ("old", "new", "expected"),
        [(36, 24, True), (24, 36, False), (36, 36, False), (0, 120, True), (36, 0, False), (0, 0, False)],
    )
    def test_compares_periods(self, old, new, expected):
        """Only a real reduction counts as shortened."""
        assert is_shortened(old, new) is expected


class TestDefaults:
    """Platform default and organization override resolution."""

    def test_built_in_defaults(self, app):
        """Without app_settings rows the built-in defaults apply."""
        with app.app_context():
            assert platform_defaults() == (
                DEFAULT_CUSTOMER_RETENTION_MONTHS,
                DEFAULT_DONOR_RETENTION_MONTHS,
            )

    def test_override_wins_and_none_falls_back(self, app):
        """A per-org value wins; None uses the (changed) platform default."""
        with app.app_context():
            AppSetting.set_int(CUSTOMER_DEFAULT_KEY, 48)
            org = Organization(name="X", slug="x-ret", donor_retention_months=0)
            assert effective_months(org) == (48, 0)
