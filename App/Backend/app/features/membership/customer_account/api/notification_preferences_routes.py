"""Customer-account routes for the Konto notification-preferences self-service (HAP-43).

Split out of routes.py purely to keep both files under this repo's
200-line convention — registered on the same customer_account_ns via the
import at the bottom of routes.py, mirroring how contact_routes.py is
imported.
"""

import uuid

from flask_restx import Resource

from app import limiter
from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import (
    customer_account_required,
    get_current_customer_account_id,
)
from app.features.membership.customer_account.api.api_models import (
    customer_account_ns,
    notification_preferences_response,
    notification_preferences_update_model,
)
from app.features.membership.customer_account.domain.notification_preference_service import (
    NotificationPreferenceService,
)


@customer_account_ns.route("/notification-preferences")
class CustomerAccountNotificationPreferences(Resource):
    """Read or update the calling account's per-type push-notification preferences."""

    @customer_account_ns.doc(
        "customer_account_get_notification_preferences", security="jwt"
    )
    @customer_account_ns.marshal_with(notification_preferences_response)
    @customer_account_required
    def get(self):
        """Return which notification types the calling account currently has enabled."""
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        return NotificationPreferenceService.get_preferences(customer_account_id)

    @customer_account_ns.doc(
        "customer_account_update_notification_preferences", security="jwt"
    )
    @customer_account_ns.expect(notification_preferences_update_model, validate=True)
    @customer_account_ns.marshal_with(notification_preferences_response)
    @customer_account_ns.response(400, "Validation error", error_model)
    @customer_account_required
    @limiter.limit("30 per minute")
    def put(self):
        """Toggle any subset of the calling account's notification types.

        Body: `{"notify_on_win": bool, "notify_on_door_open": bool}` — either
        field may be omitted to leave it unchanged, but not both.
        """
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        data = customer_account_ns.payload or {}
        return NotificationPreferenceService.update_preferences(
            customer_account_id,
            notify_on_win=data.get("notify_on_win"),
            notify_on_door_open=data.get("notify_on_door_open"),
        )
