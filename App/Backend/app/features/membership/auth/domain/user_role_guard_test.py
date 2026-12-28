"""Tests for ``reject_own_credentials_change`` (#867 finding 3: email normalization on both sides)."""

import pytest

from app.core.shared.exceptions import ValidationError
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_role_guard import (
    reject_own_credentials_change,
    validate_is_active,
)


def _caller(email):
    return User(id=7, username="admin", email=email)


@pytest.mark.parametrize(
    ("stored", "sent"),
    [
        ("admin@example.com", "admin@example.com"),
        ("Admin@EXAMPLE.com", "Admin@EXAMPLE.com"),
        ("Admin@EXAMPLE.com", "Admin@example.com"),
        (" admin@example.com ", "admin@example.com"),
    ],
)
def test_unchanged_email_is_accepted_even_if_stored_unnormalized(stored, sent):
    reject_own_credentials_change(_caller(stored), 7, sent)


@pytest.mark.parametrize("stored", ["admin@example.com", "legacy-without-at", "Admin@EXAMPLE.com"])
def test_changed_email_is_rejected(stored):
    with pytest.raises(ValidationError) as exc:
        reject_own_credentials_change(_caller(stored), 7, "other@example.com")

    assert exc.value.error_code == "user.self_credentials_via_profile"


def test_password_reset_on_self_is_rejected():
    with pytest.raises(ValidationError):
        reject_own_credentials_change(_caller("admin@example.com"), 7)


def test_other_target_is_not_checked():
    reject_own_credentials_change(_caller("admin@example.com"), 8, "other@example.com")


class TestValidateIsActive:
    """``is_active`` must be a JSON boolean, never coerced (#991 review)."""

    @pytest.mark.parametrize("value", [True, False])
    def test_booleans_pass(self, value):
        assert validate_is_active(value) is value

    @pytest.mark.parametrize("value", ["false", "true", 0, 1, None, []])
    def test_anything_else_is_refused(self, value):
        with pytest.raises(ValidationError) as exc:
            validate_is_active(value)

        assert exc.value.error_code == "user.invalid_is_active"
