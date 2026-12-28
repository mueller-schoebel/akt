"""Business logic for a CustomerAccount's push-notification preferences (HAP-43)."""

import uuid

from app import db
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.features.membership.customer_account.domain.models import CustomerAccount


class NotificationPreferenceService:
    """Read/update the calling CustomerAccount's per-type notification flags.

    One boolean column per notification type on `CustomerAccount`
    (`notify_on_win`, `notify_on_door_open`) rather than a dedicated
    preferences table: the set of types is small and fixed, and each one
    needs its own trigger code anyway. Revisit if types ever become
    configurable data instead of code.
    """

    @staticmethod
    def get_preferences(customer_account_id: uuid.UUID) -> CustomerAccount:
        """Return the calling account (its notification flags are read by the caller).

        Args:
            customer_account_id: The calling account's id.

        Returns:
            The CustomerAccount.

        Raises:
            NotFoundError: If no such account exists
                (`error_code="customer_account.not_found"`).
        """
        return NotificationPreferenceService._get_or_raise(customer_account_id)

    @staticmethod
    def update_preferences(
        customer_account_id: uuid.UUID,
        *,
        notify_on_win: bool | None = None,
        notify_on_door_open: bool | None = None,
    ) -> CustomerAccount:
        """Set any subset of the calling account's notification flags.

        Args:
            customer_account_id: The calling account's id.
            notify_on_win: New value for the "you won" flag, or None to
                leave it unchanged.
            notify_on_door_open: New value for the "new door open" flag,
                or None to leave it unchanged.

        Returns:
            The updated CustomerAccount.

        Raises:
            ValidationError: If neither flag is given
                (`error_code="notification_preferences.empty_update"`).
            NotFoundError: If no such account exists
                (`error_code="customer_account.not_found"`).
        """
        if notify_on_win is None and notify_on_door_open is None:
            raise ValidationError(
                "At least one notification preference must be provided",
                error_code="notification_preferences.empty_update",
            )
        account = NotificationPreferenceService._get_or_raise(customer_account_id)
        if notify_on_win is not None:
            account.notify_on_win = notify_on_win
        if notify_on_door_open is not None:
            account.notify_on_door_open = notify_on_door_open
        db.session.commit()
        return account

    @staticmethod
    def _get_or_raise(customer_account_id: uuid.UUID) -> CustomerAccount:
        account = db.session.get(CustomerAccount, customer_account_id)
        if account is None:
            raise NotFoundError(
                "Customer account not found",
                error_code="customer_account.not_found",
            )
        return account
