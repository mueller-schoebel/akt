"""API models for item-related endpoints."""

from flask_restx import fields

from app.core.shared.common_models import api

# Block assignment model (for nested usage in item)
item_block_assignment_model = api.model(
    "ItemBlockAssignment",
    {
        "id": fields.Integer(description="Assignment ID"),
        "block_id": fields.Integer(required=True, description="Block ID", min=1),
        "block_name": fields.String(description="Block name (read-only)"),
        "quantity": fields.Integer(
            required=True, description="Quantity assigned to this block", min=1
        ),
        "created_at": fields.DateTime(description="Creation timestamp"),
    },
)

# Base item fields
item_base = api.model(
    "ItemBase",
    {
        "name": fields.String(
            required=True, description="Item name", min_length=1, max_length=200
        ),
        "quantity": fields.Integer(
            required=True, description="Total quantity available", min=1
        ),
        "donator_id": fields.Integer(required=True, description="Donator ID", min=1),
        "raffle_start_day": fields.Integer(
            required=True,
            description="First day of raffle period (1-24)",
            min=1,
            max=24,
            default=1,
        ),
        "raffle_end_day": fields.Integer(
            required=True,
            description="Last day of raffle period (1-24)",
            min=1,
            max=24,
            default=24,
        ),
        "unit_price": fields.Float(
            required=True, description="Price per unit in EUR", min=0
        ),
        "raffle_as_single_block": fields.Boolean(
            required=False,
            description="Draw all units of this item together in one implicit block (same day); locks manual block assignments",
            default=False,
        ),
        "notes": fields.String(
            required=False, description="Additional notes", max_length=5000
        ),
    },
)

# Item creation model
item_create = api.clone(
    "ItemCreate",
    item_base,
    {
        "year": fields.Integer(
            required=False,
            description="Raffle year (defaults to the current calendar year)",
        ),
        "block_assignments": fields.List(
            fields.Nested(
                api.model(
                    "ItemBlockAssignmentCreate",
                    {
                        "block_id": fields.Integer(
                            required=True, description="Block ID"
                        ),
                        "quantity": fields.Integer(
                            required=True, description="Quantity to assign", min=1
                        ),
                    },
                )
            ),
            required=False,
            description="Optional block assignments",
        ),
    },
)

# Item update model (all fields optional for partial update)
item_update = api.model(
    "ItemUpdate",
    {
        "name": fields.String(
            required=False, description="Item name", min_length=1, max_length=200
        ),
        "quantity": fields.Integer(
            required=False, description="Total quantity available", min=1
        ),
        "donator_id": fields.Integer(required=False, description="Donator ID", min=1),
        "raffle_start_day": fields.Integer(
            required=False,
            description="First day of raffle period (1-24)",
            min=1,
            max=24,
        ),
        "raffle_end_day": fields.Integer(
            required=False,
            description="Last day of raffle period (1-24)",
            min=1,
            max=24,
        ),
        "unit_price": fields.Float(
            required=False, description="Price per unit in EUR", min=0
        ),
        "raffle_as_single_block": fields.Boolean(
            required=False,
            description="Draw all units of this item together in one implicit block (same day); locks manual block assignments",
        ),
        "notes": fields.String(
            required=False,
            description="Additional notes (empty to clear)",
            max_length=5000,
        ),
        "block_assignments": fields.List(
            fields.Nested(
                api.model(
                    "ItemBlockAssignmentUpdate",
                    {
                        "block_id": fields.Integer(
                            required=True, description="Block ID"
                        ),
                        "quantity": fields.Integer(
                            required=True, description="Quantity to assign", min=1
                        ),
                    },
                )
            ),
            required=False,
            description="Optional block assignments (replaces all existing assignments)",
        ),
    },
)

# Item response model (with relationships)
item_response = api.model(
    "ItemResponse",
    {
        "id": fields.Integer(description="Item ID"),
        "name": fields.String(description="Item name"),
        "quantity": fields.Integer(description="Total quantity"),
        "donator_id": fields.Integer(description="Donator ID"),
        "donator": fields.Raw(description="Donator details (if included)"),
        "raffle_start_day": fields.Integer(description="First day of raffle period"),
        "raffle_end_day": fields.Integer(description="Last day of raffle period"),
        "raffle_as_single_block": fields.Boolean(
            description="All units are drawn together in one implicit block"
        ),
        "year": fields.Integer(description="Raffle year"),
        "unit_price": fields.Float(description="Price per unit in EUR"),
        "notes": fields.String(description="Additional notes"),
        "block_assignments": fields.List(
            fields.Nested(item_block_assignment_model), description="Block assignments"
        ),
        "total_price": fields.Float(
            description="Total price (quantity * unit_price, calculated)"
        ),
        "assigned_quantity": fields.Integer(
            description="Total quantity assigned to blocks (calculated)"
        ),
        "available_quantity": fields.Integer(
            description="Quantity not yet assigned to blocks (calculated)"
        ),
        "created_at": fields.DateTime(description="Creation timestamp"),
        "updated_at": fields.DateTime(description="Last update timestamp"),
    },
)

# Item list response (with pagination)
item_list_response = api.model(
    "ItemListResponse",
    {
        "items": fields.List(fields.Nested(item_response)),
        "total": fields.Integer(description="Total number of items"),
        "page": fields.Integer(description="Current page"),
        "per_page": fields.Integer(description="Items per page"),
        "total_pages": fields.Integer(description="Total pages"),
        "year": fields.Integer(
            description="Year filter applied (query parameter, defaults to the current calendar year)"
        ),
    },
)

# Block assignment creation model (for adding assignments to existing items)
block_assignment_create = api.model(
    "BlockAssignmentCreate",
    {
        "block_id": fields.Integer(required=True, description="Block ID", min=1),
        "quantity": fields.Integer(
            required=True, description="Quantity to assign", min=1
        ),
    },
)
