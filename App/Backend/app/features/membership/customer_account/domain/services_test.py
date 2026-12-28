"""Tests for CustomerAccountService."""

import threading
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import bcrypt
import pytest

from app.core.shared.exceptions import (
    AlreadyExistsError,
    AuthenticationError,
)
from app.features.membership.auth.domain.password_verification import (
    DUMMY_PASSWORD_HASH,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)


class TestRegister:
    """Test cases for CustomerAccountService.register."""

    def test_creates_an_account(self, app):
        """Registering with a new email creates an account."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            assert account.id is not None
            assert account.email == "buyer@example.com"
            assert account.check_password("SecurePass123!")

    def test_rejects_duplicate_email(self, app):
        """A second registration with the same email is rejected."""
        with app.app_context():
            CustomerAccountService.register(
                email="dup@example.com", password="SecurePass123!"
            )

            with pytest.raises(AlreadyExistsError) as exc_info:
                CustomerAccountService.register(
                    email="dup@example.com", password="AnotherPass456!"
                )

            assert exc_info.value.error_code == "customer_account.email_exists"

    def test_concurrent_registrations_with_the_same_email_dont_500(self, app):
        """Two concurrent registrations with the same email: one wins, one gets a clean 409.

        Proves the check-then-insert race on the unique email index is
        caught: without the IntegrityError handler, the loser's commit
        would raise an unhandled IntegrityError instead of
        AlreadyExistsError.
        """
        thread_count = 2
        barrier = threading.Barrier(thread_count)
        results = []

        def _call_from_thread():
            barrier.wait()
            with app.app_context():
                try:
                    CustomerAccountService.register(
                        email="racer@example.com", password="SecurePass123!"
                    )
                except AlreadyExistsError as e:
                    return e.error_code
                else:
                    return "created"

        with ThreadPoolExecutor(max_workers=thread_count) as executor:
            futures = [executor.submit(_call_from_thread) for _ in range(thread_count)]
            for future in futures:
                results.append(future.result())

        assert results.count("created") == 1
        assert results.count("customer_account.email_exists") == thread_count - 1


class TestAuthenticate:
    """Test cases for CustomerAccountService.authenticate."""

    def test_authenticates_with_correct_credentials(self, app):
        """Correct email+password returns the account."""
        with app.app_context():
            CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            account = CustomerAccountService.authenticate(
                email="buyer@example.com", password="SecurePass123!"
            )

            assert account.email == "buyer@example.com"

    def test_rejects_wrong_password(self, app):
        """A wrong password raises a generic AuthenticationError."""
        with app.app_context():
            CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            with pytest.raises(AuthenticationError) as exc_info:
                CustomerAccountService.authenticate(
                    email="buyer@example.com", password="WrongPass456!"
                )

            assert exc_info.value.error_code == "customer_account.invalid_credentials"

    def test_rejects_unknown_email_with_the_same_generic_error(self, app):
        """An unknown email raises the SAME error_code as a wrong password.

        Prevents email enumeration via the login form.
        """
        with app.app_context():
            with pytest.raises(AuthenticationError) as exc_info:
                CustomerAccountService.authenticate(
                    email="nobody@example.com", password="SecurePass123!"
                )

            assert exc_info.value.error_code == "customer_account.invalid_credentials"


class TestAuthenticateConstantCost:
    """Every login attempt costs exactly one bcrypt check (issue #1002, like #995)."""

    def test_unknown_email_still_runs_bcrypt_against_the_dummy_hash(self, app):
        """An unknown email is checked against the dummy hash, so it costs as much as a wrong password."""
        with app.app_context():
            with (
                mock.patch("bcrypt.checkpw", wraps=bcrypt.checkpw) as checkpw,
                pytest.raises(AuthenticationError),
            ):
                CustomerAccountService.authenticate(
                    email="nobody@example.com", password="SecurePass123!"
                )

            checkpw.assert_called_once()
            assert checkpw.call_args.args[1] == DUMMY_PASSWORD_HASH.encode()

    def test_wrong_password_runs_bcrypt_exactly_once(self, app):
        """A known email with a wrong password costs one bcrypt check against its own hash."""
        with app.app_context():
            CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            with (
                mock.patch("bcrypt.checkpw", wraps=bcrypt.checkpw) as checkpw,
                pytest.raises(AuthenticationError),
            ):
                CustomerAccountService.authenticate(
                    email="buyer@example.com", password="WrongPass456!"
                )

            checkpw.assert_called_once()
            assert checkpw.call_args.args[1] != DUMMY_PASSWORD_HASH.encode()

    def test_audit_identity_refusal_runs_after_bcrypt(self, app):
        """The audit-identity refusal must not short-circuit before the bcrypt check."""
        with app.app_context():
            with (
                mock.patch(
                    "app.features.audit_broker.domain.audit_login_guard.is_audit_login_identity",
                    return_value=True,
                ),
                mock.patch("bcrypt.checkpw", wraps=bcrypt.checkpw) as checkpw,
                pytest.raises(AuthenticationError) as exc_info,
            ):
                CustomerAccountService.authenticate(
                    email="audit@example.com", password="SecurePass123!"
                )

            checkpw.assert_called_once()
            assert exc_info.value.error_code == "customer_account.invalid_credentials"


class TestAuthenticateEdgeInputs:
    """Over-long passwords and email casing at login (#1002 review)."""

    @pytest.mark.parametrize("password", ["Aa1!" + "a" * 96, "Aa1!" + "ä" * 36])
    @pytest.mark.parametrize("email", ["buyer@example.com", "nobody@example.com"])
    def test_password_over_72_bytes_is_invalid_credentials_not_a_crash(self, app, email, password):
        """bcrypt 5.x would raise ValueError (a 500); it must be the generic 401 for known and unknown emails."""
        with app.app_context():
            CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            with (
                mock.patch("bcrypt.checkpw", wraps=bcrypt.checkpw) as checkpw,
                pytest.raises(AuthenticationError) as exc_info,
            ):
                CustomerAccountService.authenticate(email=email, password=password)

            checkpw.assert_called_once()
            assert exc_info.value.error_code == "customer_account.invalid_credentials"

    def test_login_email_is_normalised_like_at_registration(self, app):
        """Registration stores the email stripped and lowercase, so login must match it the same way."""
        with app.app_context():
            CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            account = CustomerAccountService.authenticate(
                email="  Buyer@Example.COM ", password="SecurePass123!"
            )

            assert account.email == "buyer@example.com"
