"""Tests for the constant-cost password verification used by the login (issue #995)."""

from unittest import mock

import bcrypt
import pytest

from app.features.membership.auth.domain import password_verification
from app.features.membership.auth.domain.password_verification import (
    verify_password,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

# More than bcrypt's 72-byte limit: 100 ASCII characters, and 40 characters
# that are 80 UTF-8 bytes. bcrypt 5.x raises ValueError for both.
TOO_LONG_PASSWORDS = ["Aa1!" + "a" * 96, "Aa1!" + "ä" * 36]


def _cost(password_hash: str) -> str:
    """Return the ``$2b$NN`` prefix (algorithm and cost factor) of a bcrypt hash."""
    return password_hash[:6]


def test_dummy_hash_uses_the_same_bcrypt_cost_as_real_password_hashes():
    """The dummy hash must cost exactly as much to check as a real user's hash."""
    user = User(username="cost", email="cost@example.com")
    user.set_password("RealPass123!")

    assert _cost(password_verification.DUMMY_PASSWORD_HASH) == _cost(user.password_hash)


def test_unknown_principal_still_runs_bcrypt_against_the_dummy_hash():
    """No principal → bcrypt runs once against the dummy hash and the result is False."""
    with mock.patch("bcrypt.checkpw", wraps=bcrypt.checkpw) as checkpw:
        assert verify_password(None, "AnyPass123!") is False

    checkpw.assert_called_once()
    assert checkpw.call_args.args[1] == password_verification.DUMMY_PASSWORD_HASH.encode()


def test_known_principal_is_checked_against_its_own_hash():
    """A real principal is verified against its own hash, with one bcrypt check."""
    user = User(username="known", email="known@example.com")
    user.set_password("RealPass123!")

    with mock.patch("bcrypt.checkpw", wraps=bcrypt.checkpw) as checkpw:
        assert verify_password(user, "RealPass123!") is True
        assert verify_password(user, "WrongPass123!") is False

    assert checkpw.call_count == 2


def test_dummy_hash_uses_the_same_bcrypt_cost_as_customer_account_hashes():
    """The customer login (#1002) shares the dummy hash, so its cost must match too."""
    account = CustomerAccount(email="cost@example.com")
    account.set_password("RealPass123!")

    assert _cost(password_verification.DUMMY_PASSWORD_HASH) == _cost(account.password_hash)


@pytest.mark.parametrize("password", TOO_LONG_PASSWORDS)
@pytest.mark.parametrize("known", [False, True])
def test_password_over_72_bytes_fails_with_exactly_one_bcrypt_check(password, known):
    """Over-long passwords are a failed check, not a ValueError (500), and cost the same either way."""
    user = None
    if known:
        user = User(username="long", email="long@example.com")
        user.set_password("RealPass123!")

    with mock.patch("bcrypt.checkpw", wraps=bcrypt.checkpw) as checkpw:
        assert verify_password(user, password) is False

    checkpw.assert_called_once()
    assert checkpw.call_args.args[1] == password_verification.DUMMY_PASSWORD_HASH.encode()


@pytest.mark.parametrize("password", TOO_LONG_PASSWORDS)
@pytest.mark.parametrize("model", [User, SuperAdmin, CustomerAccount])
def test_models_reject_passwords_over_72_bytes(model, password):
    """check_password returns False and set_password refuses, never bcrypt's ValueError leaking as a 500."""
    principal = model(email="long@example.com")
    principal.set_password("RealPass123!")

    assert principal.check_password(password) is False
    with pytest.raises(ValueError, match="72 bytes"):
        principal.set_password(password)
