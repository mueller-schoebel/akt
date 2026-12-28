"""Tests for the drawn-year lock helper (AT-146, #965)."""

import pytest

from app.core.shared.exceptions import ValidationError
from app.features.tombola.draw.domain.year_lock import raise_if_year_locked


def test_no_draw_does_not_raise():
    """A year without a draw is not locked."""
    raise_if_year_locked(False, 2024, "deleted")


def test_defaults_keep_the_item_code_and_message():
    """Without overrides the helper behaves as the original item lock."""
    with pytest.raises(ValidationError) as exc:
        raise_if_year_locked(True, 2024, "edited")

    assert exc.value.error_code == "item.locked_after_draw"
    assert "Prices can no longer be edited" in str(exc.value)


def test_subject_and_error_code_are_passed_through():
    """Other write paths get their own code and message subject."""
    with pytest.raises(ValidationError) as exc:
        raise_if_year_locked(
            True,
            2024,
            "removed",
            subject="Winning numbers",
            error_code="winning_number.locked_after_draw",
        )

    assert exc.value.error_code == "winning_number.locked_after_draw"
    assert "year 2024" in str(exc.value)
    assert "Winning numbers can no longer be removed" in str(exc.value)
