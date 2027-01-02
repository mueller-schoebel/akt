"""API models for the push-subscription endpoints (HAP-27)."""

from flask_restx import Namespace, fields

from app.core.shared.utils.utc_timestamp_field import UtcTimestamp

push_subscription_ns = Namespace(
    "customer-account-push",
    description="Web Push subscription capture/removal for the customer PWA",
)

push_keys_model = push_subscription_ns.model(
    "PushSubscriptionKeys",
    {
        "p256dh": fields.String(required=True, description="Base64url-encoded client public key"),
        "auth": fields.String(required=True, description="Base64url-encoded client auth secret"),
    },
)

push_subscribe_model = push_subscription_ns.model(
    "PushSubscriptionCreate",
    {
        "endpoint": fields.String(required=True, description="The push service URL"),
        "keys": fields.Nested(push_keys_model, required=True),
    },
)

push_unsubscribe_model = push_subscription_ns.model(
    "PushSubscriptionRemove",
    {
        "endpoint": fields.String(required=True, description="The push service URL to remove"),
    },
)

push_subscription_response = push_subscription_ns.model(
    "PushSubscriptionResponse",
    {
        "id": fields.String(description="Subscription id (UUID)"),
        "endpoint": fields.String(description="The push service URL"),
        "created_at": UtcTimestamp(description="Creation timestamp"),
    },
)
