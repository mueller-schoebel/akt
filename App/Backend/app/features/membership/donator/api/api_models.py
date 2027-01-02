"""API models for donator-related endpoints."""

from flask_restx import fields

from app import api
from app.core.shared.utils.utc_timestamp_field import UtcTimestamp

donator_base = api.model(
    "DonatorBase",
    {
        "name": fields.String(
            required=True,
            description="Name of the donator",
            example="Bäckerei Müller",
            min_length=1,
            max_length=100,
        ),
        "street": fields.String(
            required=False, description="Street address", example="Hauptstraße", max_length=100
        ),
        "house_number": fields.String(
            required=False, description="House number", example="42", max_length=20
        ),
        "city": fields.String(
            required=False, description="City", example="München", max_length=100
        ),
        "postal_code": fields.String(
            required=False, description="Postal code (5 digits)", example="80331", max_length=10
        ),
        "phone": fields.String(
            required=False, description="Phone number", example="+49 89 12345678", max_length=20
        ),
        "email": fields.String(
            required=False,
            description="Email address",
            example="info@baeckerei-mustermann.example",
            max_length=120,
        ),
        "notes": fields.String(
            required=False, description="Notes about the donator", max_length=2000
        ),
        "website_url": fields.String(
            required=False,
            description="Donator's website URL",
            example="https://baeckerei-mustermann.example",
            max_length=255,
        ),
        "raffle_items_on_single_day": fields.Boolean(
            required=False,
            description="Draw all units of all items of this donator on one day per year; locks manual block assignments",
        ),
    },
)

donator_create = api.inherit("DonatorCreate", donator_base)

donator_update = api.model(
    "DonatorUpdate",
    {
        "name": fields.String(
            required=False,
            description="Name of the donator",
            example="Bäckerei Müller",
            min_length=1,
            max_length=100,
        ),
        "street": fields.String(
            required=False, description="Street address", example="Hauptstraße", max_length=100
        ),
        "house_number": fields.String(
            required=False, description="House number", example="42", max_length=20
        ),
        "city": fields.String(
            required=False, description="City", example="München", max_length=100
        ),
        "postal_code": fields.String(
            required=False, description="Postal code (5 digits)", example="80331", max_length=10
        ),
        "phone": fields.String(
            required=False, description="Phone number", example="+49 89 12345678", max_length=20
        ),
        "email": fields.String(
            required=False,
            description="Email address",
            example="info@baeckerei-mustermann.example",
            max_length=120,
        ),
        "notes": fields.String(
            required=False, description="Notes about the donator", max_length=2000
        ),
        "website_url": fields.String(
            required=False,
            description="Donator's website URL",
            example="https://baeckerei-mustermann.example",
            max_length=255,
        ),
        "raffle_items_on_single_day": fields.Boolean(
            required=False,
            description="Draw all units of all items of this donator on one day per year; locks manual block assignments",
        ),
    },
)

donator_response = api.inherit(
    "DonatorResponse",
    donator_base,
    {
        "id": fields.Integer(description="Unique identifier"),
        "created_at": UtcTimestamp(description="Creation timestamp"),
        "updated_at": UtcTimestamp(description="Last update timestamp"),
        "has_logo": fields.Boolean(description="Whether the donator has an uploaded logo"),
    },
)

donator_detail_response = api.inherit(
    "DonatorDetailResponse",
    donator_response,
    {
        "removable_block_assignments": fields.Integer(
            description="Block assignments that switching raffle_items_on_single_day on would remove"
        ),
    },
)

donator_update_response = api.inherit(
    "DonatorUpdateResponse",
    donator_response,
    {
        "removed_block_assignments": fields.Integer(
            description="Block assignments removed by switching raffle_items_on_single_day on"
        ),
    },
)

donator_list_response = api.model(
    "DonatorListResponse",
    {
        "donators": fields.List(
            fields.Nested(donator_response), description="List of donators"
        ),
        "total": fields.Integer(
            description="Total number of donators matching the filter"
        ),
        "page": fields.Integer(description="Current page number"),
        "per_page": fields.Integer(description="Items per page"),
        "total_pages": fields.Integer(description="Total number of pages"),
    },
)
