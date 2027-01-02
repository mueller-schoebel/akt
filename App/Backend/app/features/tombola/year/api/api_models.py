"""API models for Year Metadata endpoints."""

from flask_restx import fields

from app import api

year_metadata_base = api.model(
    "YearMetadataBase",
    {
        "highest_ticket_number": fields.Integer(
            required=True,
            description="Highest valid winning number for this year (must be >= 0)",
            example=5000,
            min=0,
        ),
        "max_double_winners": fields.Integer(
            required=True,
            description="Maximum number of distinct winning numbers that can win exactly 2 times",
            example=3,
            min=0,
        ),
        "max_triple_winners": fields.Integer(
            required=True,
            description="Maximum number of distinct winning numbers that can win exactly 3 times",
            example=1,
            min=0,
        ),
    },
)

year_metadata_create = api.inherit("YearMetadataCreate", year_metadata_base)

year_metadata_update = api.inherit("YearMetadataUpdate", year_metadata_base)

year_metadata_response = api.inherit(
    "YearMetadataResponse",
    year_metadata_base,
    {
        "id": fields.Integer(description="Unique identifier", example=1),
        "year": fields.Integer(description="Year (e.g. 2025)", example=2025),
        "created_at": fields.String(
            description="Creation timestamp", example="2025-11-23T18:00:00Z"
        ),
        "updated_at": fields.String(
            description="Last update timestamp", example="2025-11-23T18:00:00Z"
        ),
    },
)

year_metadata_detail_response = api.inherit(
    "YearMetadataDetailResponse",
    year_metadata_response,
    {
        "numbers_above_highest": fields.List(
            fields.Integer,
            description="Stored winning numbers above the highest number (the first 50); "
            "they can never win",
        ),
    },
)

year_metadata_error_response = api.model(
    "YearMetadataErrorResponse",
    {
        "error": fields.String(description="Error type", example="ValidationError"),
        "message": fields.String(
            description="Error message", example="Validation failed"
        ),
        "fields": fields.Raw(
            description="Field-specific errors",
            example={"highest_ticket_number": "Must be >= 0"},
        ),
    },
)
