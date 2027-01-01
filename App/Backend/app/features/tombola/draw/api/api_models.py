"""API models for draw-related endpoints.

This module defines Flask-RESTX models (schemas) for draw/raffle API requests
and responses. These schemas are used for Swagger documentation and validation.
"""

from flask_restx import fields

from app.core.shared.common_models import api

# Draw assignment model (nested in draw result)
draw_assignment_model = api.model(
    "DrawAssignment",
    {
        "day": fields.Integer(
            required=True, description="Day of advent calendar (1-24)", min=1, max=24
        ),
        "winning_number": fields.Integer(
            required=True, description="Winning number that won this item"
        ),
        "customer_id": fields.Integer(
            required=True, description="Customer ID who owns the winning number"
        ),
        "customer_name": fields.String(description="Customer full name"),
        "item_id": fields.Integer(required=True, description="Item ID that was won"),
        "item_name": fields.String(required=True, description="Item name"),
        "item_value": fields.Float(description="Item value in EUR"),
        "block_id": fields.Integer(
            required=False, description="Block ID if item belongs to block"
        ),
        "block_name": fields.String(
            required=False, description="Block name if item belongs to block"
        ),
    },
)


# Draw statistics model
draw_statistics_model = api.model(
    "DrawStatistics",
    {
        "items_assigned": fields.Integer(description="Number of items assigned"),
        "items_unassigned": fields.Integer(description="Number of items not assigned"),
        "unique_winners": fields.Integer(
            description="Number of unique winning numbers"
        ),
        "days_with_draws": fields.Integer(
            description="Number of days with at least one draw"
        ),
    },
)


# Draw results detail (nested in draw result)
draw_results_detail_model = api.model(
    "DrawResultsDetail",
    {
        "year": fields.Integer(required=True, description="Tombola year"),
        "draw_at": fields.String(
            required=True, description="Timestamp when draw was executed (ISO format)"
        ),
        "total_items": fields.Integer(description="Total number of items in draw"),
        "total_assignments": fields.Integer(
            description="Total number of assignments made"
        ),
        "assignments": fields.List(
            fields.Nested(draw_assignment_model),
            description="List of all prize assignments",
        ),
        "statistics": fields.Nested(
            draw_statistics_model, description="Draw statistics"
        ),
    },
)


single_day_donator_model = api.model(
    "SingleDayDonator",
    {
        "id": fields.Integer(description="Donator ID"),
        "name": fields.String(description="Current name of the donator"),
    },
)


# Main draw result model (API response)
draw_result_model = api.model(
    "DrawResult",
    {
        "id": fields.Integer(required=True, description="Draw result ID"),
        "year": fields.Integer(required=True, description="Tombola year"),
        "draw_at": fields.String(
            required=True, description="Timestamp when draw was executed (ISO format)"
        ),
        "results": fields.Nested(
            draw_results_detail_model,
            required=True,
            description="Detailed draw results",
        ),
        "superseded_at": fields.String(
            description="When a newer draw of the year replaced this one (ISO format), else null"
        ),
        "single_day_donators": fields.List(
            fields.Nested(single_day_donator_model),
            description="Donors whose prizes were all drawn on one day; null if not recorded",
        ),
        "created_at": fields.String(
            description="Record creation timestamp (ISO format)"
        ),
        "updated_at": fields.String(
            description="Record last update timestamp (ISO format)"
        ),
    },
)


# Draw request model (for POST /api/draws/{year})
draw_request_model = api.model(
    "DrawRequest",
    {
        "force": fields.Boolean(
            required=False,
            default=False,
            description="Force re-run draw even if one already exists for this year",
        )
    },
)


# Draw list model (for listing multiple draws)
draw_list_model = api.model(
    "DrawList",
    {
        "draws": fields.List(
            fields.Nested(draw_result_model), description="List of draw results"
        ),
        "total": fields.Integer(description="Total number of draws"),
    },
)


# Export all models for use in routes
__all__ = [
    "draw_assignment_model",
    "draw_statistics_model",
    "draw_results_detail_model",
    "draw_result_model",
    "draw_request_model",
    "draw_list_model",
]
