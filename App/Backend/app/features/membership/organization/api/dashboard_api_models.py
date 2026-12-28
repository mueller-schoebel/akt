"""Org-admin dashboard API models (HAP-29)."""

from flask_restx import fields

from app import api

registration_breakdown_model = api.model(
    "RegistrationBreakdown",
    {
        "pwa": fields.Integer(
            description="Customers linked to a PWA account (portal_account_id set)",
            example=18,
        ),
        "paper": fields.Integer(
            description="Customers with no linked PWA account", example=7
        ),
    },
)

dashboard_stats_response = api.model(
    "DashboardStats",
    {
        "pending_change_requests": fields.Integer(
            description=(
                "DrawAssignments of each year's newest draw with an unresolved customer "
                "change request (year-scoped)"
            ),
            example=3,
        ),
        "pending_contact_changes": fields.Integer(
            description="Customers with an unresolved contact change (org-wide)",
            example=1,
        ),
        "registration_breakdown": fields.Nested(
            registration_breakdown_model,
            description="PWA vs. paper customer counts (org-wide, not year-scoped)",
        ),
        "fulfillment_breakdown": fields.Raw(
            description=(
                "Units (SUM(quantity)) with a winner of each year's latest draw, keyed by "
                "status (offen/verteilt/problem)"
            ),
            example={"offen": 40, "verteilt": 30, "problem": 2},
        ),
        "delivery_method_breakdown": fields.Raw(
            description=(
                "Units (SUM(quantity)) with a winner of each year's latest draw, keyed by "
                "delivery_method"
            ),
            example={"Versand": 42, "Abholung": 10},
        ),
    },
)

dashboard_progress_response = api.model(
    "DashboardProgress",
    {
        "year": fields.Integer(description="Tombola year the figures belong to", example=2026),
        "item_count": fields.Integer(description="Prize positions (items) of the year", example=120),
        "unit_count": fields.Integer(description="Prize units: SUM(items.quantity)", example=150),
        "total_value": fields.Float(
            description="Value in the org currency: SUM(unit_price * quantity)", example=2450.5
        ),
        "has_draw": fields.Boolean(description="Whether a draw exists for the year", example=True),
        "drawn_units": fields.Integer(
            description="Units with a winner in the year's latest draw", example=140
        ),
        "unassigned_units": fields.Integer(
            description="Units without a winner in the year's latest draw", example=10
        ),
        "delivered_units": fields.Integer(
            description="Units with a winner and status 'verteilt'", example=70
        ),
        "delivery_rate": fields.Float(
            description="delivered_units / drawn_units as a 0..1 ratio; null if drawn_units is 0",
            example=0.5,
        ),
    },
)

delivery_day_model = api.model(
    "DeliveryDay",
    {
        "day": fields.Integer(description="Door day of the Advent calendar (1-24)", example=3),
        "offen": fields.Integer(description="Units with a winner, status 'offen'", example=4),
        "verteilt": fields.Integer(description="Units with a winner, status 'verteilt'", example=2),
        "problem": fields.Integer(description="Units with a winner, status 'problem'", example=1),
    },
)

dashboard_delivery_by_day_response = api.model(
    "DashboardDeliveryByDay",
    {
        "year": fields.Integer(description="Tombola year the figures belong to", example=2026),
        "has_draw": fields.Boolean(description="Whether a draw exists for the year", example=True),
        "days": fields.List(
            fields.Nested(delivery_day_model),
            description="Always 24 entries (day 1-24): units of the year's latest draw by status",
        ),
        "unassigned_units": fields.Integer(
            description="Units without a winner in the latest draw (not part of 'days')",
            example=3,
        ),
    },
)
