"""Routes for capturing/removing a CustomerAccount's Web Push subscriptions (HAP-27)."""

import uuid

from flask import request
from flask_restx import Resource

from app import limiter
from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import (
    customer_account_required,
    get_current_customer_account_id,
)
from app.features.membership.customer_account.api.push_api_models import (
    push_subscribe_model,
    push_subscription_ns,
    push_subscription_response,
    push_unsubscribe_model,
)
from app.features.membership.customer_account.domain.push_subscription_service import (
    PushSubscriptionService,
)


@push_subscription_ns.route("/subscribe")
class PushSubscribe(Resource):
    """Capture the calling account's browser push subscription."""

    @push_subscription_ns.doc("push_subscribe", security="jwt")
    @push_subscription_ns.expect(push_subscribe_model, validate=True)
    @push_subscription_ns.marshal_with(push_subscription_response)
    @push_subscription_ns.response(400, "Validation error", error_model)
    @customer_account_required
    @limiter.limit("30 per minute")
    def post(self):
        """Store (or refresh) the calling account's push subscription."""
        data = push_subscription_ns.payload or {}
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        return PushSubscriptionService.subscribe(
            customer_account_id=customer_account_id,
            endpoint=data["endpoint"],
            p256dh=data["keys"]["p256dh"],
            auth=data["keys"]["auth"],
            user_agent=request.headers.get("User-Agent"),
        )


@push_subscription_ns.route("/unsubscribe")
class PushUnsubscribe(Resource):
    """Remove the calling account's browser push subscription."""

    @push_subscription_ns.doc("push_unsubscribe", security="jwt")
    @push_subscription_ns.expect(push_unsubscribe_model, validate=True)
    @push_subscription_ns.response(204, "Removed")
    @push_subscription_ns.response(404, "Not found", error_model)
    @customer_account_required
    @limiter.limit("30 per minute")
    def post(self):
        """Remove the calling account's push subscription for the given endpoint."""
        data = push_subscription_ns.payload or {}
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        PushSubscriptionService.unsubscribe(
            customer_account_id=customer_account_id, endpoint=data["endpoint"]
        )
        return "", 204
