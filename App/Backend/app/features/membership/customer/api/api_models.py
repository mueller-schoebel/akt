"""API models for customer endpoints Swagger documentation."""

from flask_restx import Namespace, fields

customer_ns = Namespace("customers", description="Customer management operations")

customer_base = customer_ns.model(
    "CustomerBase",
    {
        "first_name": fields.String(
            required=True,
            description="Customer first name",
            min_length=1,
            max_length=100,
        ),
        "last_name": fields.String(
            required=True,
            description="Customer last name",
            min_length=1,
            max_length=100,
        ),
        "email": fields.String(
            required=False, description="Email address", max_length=255
        ),
        "phone": fields.String(
            required=False, description="Phone number", max_length=50
        ),
        "street": fields.String(
            required=False, description="Street and house number", max_length=200
        ),
        "city": fields.String(required=False, description="City name", max_length=100),
        "postal_code": fields.String(
            required=False, description="Postal/ZIP code", max_length=20
        ),
        "notes": fields.String(
            required=False, description="Additional notes", max_length=5000
        ),
    },
)

winning_number_model = customer_ns.model(
    "WinningNumber",
    {
        "number": fields.Integer(required=True, description="Winning number", min=1),
        "year": fields.Integer(required=True, description="Year", min=2020, max=2100),
    },
)

winning_number_response = customer_ns.model(
    "WinningNumberResponse",
    {
        "id": fields.Integer(description="Winning number ID"),
        "customer_id": fields.Integer(description="Customer ID (null until claimed)"),
        "number": fields.Integer(description="Winning number"),
        "year": fields.Integer(description="Year"),
        "created_at": fields.DateTime(description="Creation timestamp"),
        "late_claimed_at": fields.DateTime(
            description="When the ticket was claimed after its year's draw, else null"
        ),
    },
)

winning_number_bulk_generate_request = customer_ns.model(
    "WinningNumberBulkGenerateRequest",
    {
        "year": fields.Integer(required=True, description="Year", min=2020, max=2100),
        "count": fields.Integer(
            required=True, description="How many blank numbers to generate (1..count)"
        ),
    },
)

winning_number_bulk_generate_response = customer_ns.model(
    "WinningNumberBulkGenerateResponse",
    {
        "created": fields.Integer(description="Number of winning numbers created"),
    },
)

customer_create = customer_ns.clone(
    "CustomerCreate",
    customer_base,
    {
        "winning_numbers": fields.List(
            fields.Nested(winning_number_model),
            required=False,
            description="Optional winning numbers",
        ),
    },
)

customer_update = customer_ns.model(
    "CustomerUpdate",
    {
        "first_name": fields.String(
            required=False,
            description="Customer first name",
            min_length=1,
            max_length=100,
        ),
        "last_name": fields.String(
            required=False,
            description="Customer last name",
            min_length=1,
            max_length=100,
        ),
        "email": fields.String(
            required=False, description="Email address (empty to clear)", max_length=255
        ),
        "phone": fields.String(
            required=False, description="Phone number (empty to clear)", max_length=50
        ),
        "street": fields.String(
            required=False,
            description="Street and house number (empty to clear)",
            max_length=200,
        ),
        "city": fields.String(
            required=False, description="City name (empty to clear)", max_length=100
        ),
        "postal_code": fields.String(
            required=False,
            description="Postal/ZIP code (empty to clear)",
            max_length=20,
        ),
        "notes": fields.String(
            required=False,
            description="Additional notes (empty to clear)",
            max_length=5000,
        ),
    },
)

customer_response = customer_ns.model(
    "CustomerResponse",
    {
        "id": fields.Integer(description="Customer ID"),
        "first_name": fields.String(description="Customer first name"),
        "last_name": fields.String(description="Customer last name"),
        "email": fields.String(description="Email address"),
        "phone": fields.String(description="Phone number"),
        "street": fields.String(description="Street and house number"),
        "city": fields.String(description="City name"),
        "postal_code": fields.String(description="Postal/ZIP code"),
        "notes": fields.String(description="Additional notes"),
        "pending_contact_change": fields.Raw(
            description="Unresolved self-service contact change, or null"
        ),
        "data_origin": fields.String(
            description="Who created the customer, null if unknown",
            enum=["organizer", "customer"],
        ),
        "created_at": fields.DateTime(description="Creation timestamp"),
        "updated_at": fields.DateTime(description="Last update timestamp"),
        "winning_numbers": fields.List(
            fields.Nested(winning_number_response), description="Winning numbers"
        ),
    },
)

customer_list_response = customer_ns.model(
    "CustomerListResponse",
    {
        "customers": fields.List(fields.Nested(customer_response)),
        "total": fields.Integer(description="Total number of customers"),
        "page": fields.Integer(description="Current page"),
        "per_page": fields.Integer(description="Items per page"),
        "total_pages": fields.Integer(description="Total pages"),
        "year": fields.Integer(
            description="Year filter applied to winning numbers (query parameter, defaults to the current calendar year)"
        ),
    },
)

winning_number_assignment = customer_ns.model(
    "WinningNumberAssignment",
    {
        "number": fields.Integer(required=True, description="Winning number", min=1),
        "year": fields.Integer(required=True, description="Year", min=2020, max=2100),
        "customer_id": fields.Integer(
            required=False, description="Customer ID (null to unassign)"
        ),
    },
)
