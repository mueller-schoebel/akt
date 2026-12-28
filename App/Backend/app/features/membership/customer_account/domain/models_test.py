"""Tests for the CustomerAccount model."""

import pytest

from app import db
from app.features.membership.customer_account.domain.models import CustomerAccount


class TestCustomerAccountModel:
    """Test cases for the CustomerAccount model."""

    def test_create_customer_account(self, app):
        """A CustomerAccount can be created with an email and password."""
        with app.app_context():
            account = CustomerAccount(email="buyer@example.com")
            account.set_password("SecurePass123!")

            db.session.add(account)
            db.session.commit()

            assert account.id is not None
            assert account.email == "buyer@example.com"
            assert account.created_at is not None

    def test_password_hashing(self, app):
        """The password is hashed, not stored as plain text."""
        with app.app_context():
            account = CustomerAccount(email="buyer@example.com")
            account.set_password("SecurePass123!")

            assert account.password_hash != "SecurePass123!"
            assert len(account.password_hash) > 50

    def test_password_verification(self, app):
        """check_password verifies the correct password and rejects a wrong one."""
        with app.app_context():
            account = CustomerAccount(email="buyer@example.com")
            account.set_password("SecurePass123!")

            assert account.check_password("SecurePass123!") is True
            assert account.check_password("WrongPass123!") is False

    def test_password_too_short_is_rejected(self, app):
        """set_password rejects passwords shorter than 8 characters."""
        with app.app_context():
            account = CustomerAccount(email="buyer@example.com")

            with pytest.raises(ValueError, match="at least 8 characters"):
                account.set_password("short")

    def test_email_must_be_unique(self, app):
        """Two accounts cannot share the same email."""
        with app.app_context():
            account1 = CustomerAccount(email="dup@example.com")
            account1.set_password("SecurePass123!")
            db.session.add(account1)
            db.session.commit()

            account2 = CustomerAccount(email="dup@example.com")
            account2.set_password("SecurePass123!")
            db.session.add(account2)

            with pytest.raises(Exception):  # noqa: B017 - IntegrityError, driver-specific
                db.session.commit()
            db.session.rollback()

    def test_to_dict_excludes_password_hash(self, app):
        """to_dict never includes the password hash."""
        with app.app_context():
            account = CustomerAccount(
                email="buyer@example.com", first_name="Ada", last_name="Lovelace"
            )
            account.set_password("SecurePass123!")
            db.session.add(account)
            db.session.commit()

            data = account.to_dict()

            assert "password_hash" not in data
            assert data["email"] == "buyer@example.com"
            assert data["first_name"] == "Ada"
            assert data["last_name"] == "Lovelace"
            assert data["id"] == str(account.id)

    def test_notification_preferences_default_to_win_on_door_open_off(self, app):
        """A new account gets win pushes but must opt into door-open pushes (HAP-43)."""
        with app.app_context():
            account = CustomerAccount(email="buyer@example.com")
            account.set_password("SecurePass123!")

            db.session.add(account)
            db.session.commit()

            assert account.notify_on_win is True
            assert account.notify_on_door_open is False
            data = account.to_dict()
            assert data["notify_on_win"] is True
            assert data["notify_on_door_open"] is False
