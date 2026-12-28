"""Tests for NotificationPreferenceService."""

import uuid

import pytest

from app.core.shared.exceptions import NotFoundError, ValidationError
from app.features.membership.customer_account.domain.notification_preference_service import (
    NotificationPreferenceService,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)


class TestGetPreferences:
    """Test cases for NotificationPreferenceService.get_preferences."""

    def test_returns_the_account_with_its_default_flags(self, app):
        """A freshly registered account has win on and door-open off by default."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            result = NotificationPreferenceService.get_preferences(account.id)

            assert result.notify_on_win is True
            assert result.notify_on_door_open is False

    def test_raises_not_found_for_an_unknown_account(self, app):
        """An unknown account id raises NotFoundError with the expected error_code."""
        with app.app_context():
            with pytest.raises(NotFoundError) as exc_info:
                NotificationPreferenceService.get_preferences(uuid.uuid4())

            assert exc_info.value.error_code == "customer_account.not_found"


class TestUpdatePreferences:
    """Test cases for NotificationPreferenceService.update_preferences."""

    def test_disables_win_notifications(self, app):
        """Setting notify_on_win=False persists across a fresh read."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            updated = NotificationPreferenceService.update_preferences(
                account.id, notify_on_win=False
            )

            assert updated.notify_on_win is False
            reread = NotificationPreferenceService.get_preferences(account.id)
            assert reread.notify_on_win is False

    def test_enables_door_open_without_touching_win(self, app):
        """Updating only notify_on_door_open leaves notify_on_win unchanged."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )
            NotificationPreferenceService.update_preferences(
                account.id, notify_on_win=False
            )

            updated = NotificationPreferenceService.update_preferences(
                account.id, notify_on_door_open=True
            )

            assert updated.notify_on_door_open is True
            assert updated.notify_on_win is False

    def test_updates_both_flags_at_once(self, app):
        """Both flags can be set in a single call."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            updated = NotificationPreferenceService.update_preferences(
                account.id, notify_on_win=False, notify_on_door_open=True
            )

            assert updated.notify_on_win is False
            assert updated.notify_on_door_open is True

    def test_rejects_an_empty_update(self, app):
        """Passing neither flag raises ValidationError with the expected error_code."""
        with app.app_context():
            account = CustomerAccountService.register(
                email="buyer@example.com", password="SecurePass123!"
            )

            with pytest.raises(ValidationError) as exc_info:
                NotificationPreferenceService.update_preferences(account.id)

            assert exc_info.value.error_code == "notification_preferences.empty_update"

    def test_raises_not_found_for_an_unknown_account(self, app):
        """An unknown account id raises NotFoundError with the expected error_code."""
        with app.app_context():
            with pytest.raises(NotFoundError) as exc_info:
                NotificationPreferenceService.update_preferences(
                    uuid.uuid4(), notify_on_win=False
                )

            assert exc_info.value.error_code == "customer_account.not_found"
