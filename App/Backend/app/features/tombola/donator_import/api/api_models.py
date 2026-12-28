"""API models for the donator-import preview/commit endpoints."""

from flask_restx import fields

from app import api

import_draft_item = api.model(
    "ImportDraftItem",
    {
        "name": fields.String(description="Item name"),
        "quantity": fields.Integer(description="Item quantity"),
        "unit_price": fields.Float(description="Computed per-unit price"),
        "notes": fields.String(
            description="Item notes, including any fallback annotations"
        ),
        "raffle_start_day": fields.Integer(description="First raffle day (1-24)"),
        "raffle_end_day": fields.Integer(description="Last raffle day (1-24)"),
        "value_missing": fields.Boolean(
            description="True if the source row had no parseable value"
        ),
        "quantity_missing": fields.Boolean(
            description="True if the source row had no parseable quantity"
        ),
        "merged_row_count": fields.Integer(
            description="Number of source rows merged into this item"
        ),
        "range_invalid": fields.Boolean(
            description=(
                "True if the source min./max. Tag values were outside 1-24 or "
                "in the wrong order and had to be corrected (see notes)"
            )
        ),
        "name_too_long": fields.Boolean(
            description="True if the item name exceeds the 200-character DB limit"
        ),
    },
)

import_draft_donator = api.model(
    "ImportDraftDonator",
    {
        "name": fields.String(description="Donator name"),
        "email": fields.String(description="Donator email", allow_null=True),
        "notes": fields.String(description="Aggregated donator notes", allow_null=True),
        "items": fields.List(fields.Nested(import_draft_item)),
        "name_too_long": fields.Boolean(
            description="True if the donator name exceeds the 100-character DB limit"
        ),
    },
)

import_status_response = api.model(
    "ImportStatusResponse",
    {
        "enabled": fields.Boolean(
            description="Whether the Excel import feature is currently enabled"
        ),
    },
)

import_preview_response = api.model(
    "ImportPreviewResponse",
    {"donors": fields.List(fields.Nested(import_draft_donator))},
)

import_commit_response = api.model(
    "ImportCommitResponse",
    {
        "donators_created": fields.Integer(),
        "items_created": fields.Integer(),
    },
)
