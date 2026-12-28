"""API models for block-related endpoints."""

from flask_restx import fields

from app.core.shared.common_models import api

# Base block fields
block_base = api.model(
    "BlockBase",
    {
        "name": fields.String(
            required=True,
            description="Block name (unique)",
            min_length=1,
            max_length=100,
        ),
        "start_day": fields.Integer(
            required=True,
            description="Start day of raffle (1-24)",
            min=1,
            max=24,
        ),
        "end_day": fields.Integer(
            required=True,
            description="End day of raffle (1-24)",
            min=1,
            max=24,
        ),
        "notes": fields.String(
            required=False, description="Additional notes", max_length=5000
        ),
    },
)

# Block creation model
block_create = api.clone("BlockCreate", block_base)

# Block update model (all fields optional)
block_update = api.model(
    "BlockUpdate",
    {
        "name": fields.String(
            required=False,
            description="Block name (unique)",
            min_length=1,
            max_length=100,
        ),
        "start_day": fields.Integer(
            required=False,
            description="Start day of raffle (1-24)",
            min=1,
            max=24,
        ),
        "end_day": fields.Integer(
            required=False,
            description="End day of raffle (1-24)",
            min=1,
            max=24,
        ),
        "notes": fields.String(
            required=False,
            description="Additional notes (empty to clear)",
            max_length=5000,
        ),
    },
)

# Block response model
block_response = api.model(
    "BlockResponse",
    {
        "id": fields.Integer(description="Block ID"),
        "name": fields.String(description="Block name"),
        "start_day": fields.Integer(description="Start day of raffle"),
        "end_day": fields.Integer(description="End day of raffle"),
        "notes": fields.String(description="Additional notes"),
        "created_at": fields.DateTime(description="Creation timestamp"),
        "updated_at": fields.DateTime(description="Last update timestamp"),
        "item_assignments": fields.List(
            fields.Raw(), description="Item assignments (if included)"
        ),
    },
)

# Block list response
block_list_response = api.model(
    "BlockListResponse",
    {
        "blocks": fields.List(fields.Nested(block_response)),
        "total": fields.Integer(description="Total number of blocks matching the filter"),
        "page": fields.Integer(description="Current page number"),
        "per_page": fields.Integer(description="Items per page"),
        "total_pages": fields.Integer(description="Total number of pages"),
    },
)
