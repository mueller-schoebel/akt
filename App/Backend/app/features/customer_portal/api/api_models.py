"""API models for the public customer-portal endpoints."""

from flask_restx import Namespace, fields

customer_portal_ns = Namespace(
    "customer-portal",
    description="Public, unauthenticated endpoints for the customer-facing PWA",
)

status_response = customer_portal_ns.model(
    "CustomerPortalStatus",
    {
        "status": fields.String(description="Liveness indicator", example="ok"),
    },
)

prize_response = customer_portal_ns.model(
    "PublicCalendarPrize",
    {
        "sponsor_name": fields.String(description="Sponsor/donor name"),
        "item_name": fields.String(description="Prize name"),
        "winning_number": fields.Integer(description="Drawn winning number"),
    },
)

door_response = customer_portal_ns.model(
    "PublicCalendarDoor",
    {
        "day": fields.Integer(required=True, description="Door number (1-24)"),
        "locked": fields.Boolean(
            required=True, description="Whether this door is still locked"
        ),
        "prizes": fields.List(
            fields.Nested(prize_response),
            default=[],
            description="Prizes drawn for this door; empty while locked or undrawn",
        ),
    },
)

_calendar_clock_fields = {
    "simulated_date": fields.String(
        description="ISO date the org's calendar is simulating 'today' as, "
        "or null if using the real date",
        example="2026-12-15",
    ),
}

calendar_clock_response = customer_portal_ns.model(
    "CalendarClockState", _calendar_clock_fields
)

vapid_public_key_response = customer_portal_ns.model(
    "VapidPublicKey",
    {
        "public_key": fields.String(
            description="VAPID public key, base64url-encoded, for PushManager.subscribe()"
        ),
    },
)

organization_response = customer_portal_ns.model(
    "PublicOrganization",
    {
        "name": fields.String(
            description="Organization display name, shown in the PWA app header",
            example="Gewerbeverein Musterstadt",
        ),
        "slug": fields.String(
            description="The organization's public slug, as used in /kunde/<slug>",
            example="gewerbeverein-musterstadt",
        ),
    },
)

delivery_method_response = customer_portal_ns.model(
    "PublicDeliveryMethod",
    {
        "id": fields.Integer(description="Delivery method id"),
        "name": fields.String(description="Delivery method name"),
        "is_default": fields.Boolean(description="Whether this is a default method"),
    },
)

customer_portal_admin_ns = Namespace(
    "customer-portal-admin",
    description="JWT endpoints for the customer-facing PWA (demo calendar clock)",
)

calendar_clock_admin_response = customer_portal_admin_ns.model(
    "AdminCalendarClockState", _calendar_clock_fields
)
