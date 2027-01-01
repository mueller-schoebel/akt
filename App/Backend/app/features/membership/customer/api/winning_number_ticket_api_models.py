"""API models for the admin ticket list (winning numbers with claim URLs)."""

from flask_restx import fields

from app.features.membership.customer.api.api_models import (
    customer_ns,
    winning_number_response,
)

winning_number_list_item = customer_ns.clone(
    "WinningNumberListItem",
    winning_number_response,
    {
        "claim_url": fields.String(
            description="Claim deep link the ticket's QR code encodes (admin-visible only)"
        ),
        "customer_name": fields.String(
            description="Linked customer's full name, null for a blank ticket"
        ),
        "customer_data_origin": fields.String(
            description="Who created the linked customer, null if unknown or a blank ticket",
            enum=["organizer", "customer"],
        ),
    },
)

winning_number_list_response = customer_ns.model(
    "WinningNumberListResponse",
    {
        "winning_numbers": fields.List(fields.Nested(winning_number_list_item)),
        "total": fields.Integer(description="Total number of matching tickets"),
        "page": fields.Integer(description="Current page"),
        "per_page": fields.Integer(description="Items per page"),
        "total_pages": fields.Integer(description="Total pages"),
        "year": fields.Integer(description="Year the list is scoped to"),
    },
)
