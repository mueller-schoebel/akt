"""API models for org-admin self-service organization settings (AT-200)."""

from flask_restx import fields

from app import api

organization_currency_update = api.model(
    "OrganizationCurrencyUpdate",
    {
        "currency": fields.String(
            required=True, description="ISO 4217 currency code", example="EUR"
        ),
    },
)

organization_currency_response = api.model(
    "OrganizationCurrencyResponse",
    {
        "currency": fields.String(description="The organization's current currency code"),
    },
)

organization_retention_update = api.model(
    "OrganizationRetentionUpdate",
    {
        "customer_retention_months": fields.Integer(
            description="Months after season end (12-120), 0 = never, null = platform default",
            allow_null=True,
        ),
        "donor_retention_months": fields.Integer(
            description="Months after season end (12-120), 0 = never, null = platform default",
            allow_null=True,
        ),
    },
)

organization_retention_response = api.model(
    "OrganizationRetentionResponse",
    {
        "customer_retention_months": fields.Integer(allow_null=True),
        "donor_retention_months": fields.Integer(allow_null=True),
        "effective_customer_months": fields.Integer(),
        "effective_donor_months": fields.Integer(),
        "default_customer_months": fields.Integer(),
        "default_donor_months": fields.Integer(),
        "min_months": fields.Integer(),
        "max_months": fields.Integer(),
        "affected_customers": fields.Integer(description="Customers a run would anonymize now"),
        "affected_donors": fields.Integer(description="Donors a run would anonymize now"),
        "spared_customers_open_prize": fields.Integer(),
    },
)

organization_retention_period = api.model(
    "ShortenedRetentionPeriod",
    {
        "group": fields.String(enum=["customers", "donors"]),
        "old_months": fields.Integer(description="Months in force (0 = never)"),
        "new_months": fields.Integer(description="New months"),
    },
)

organization_retention_preview = api.model(
    "OrganizationRetentionPreview",
    {
        "shortened": fields.Boolean(description="At least one period gets shorter, otherwise all counts are 0"),
        "periods": fields.List(
            fields.Nested(organization_retention_period), description="The periods that get shorter"
        ),
        "affected_customers": fields.Integer(description="Customers due at the next run"),
        "affected_donors": fields.Integer(description="Donors due at the next run"),
        "additional_customers": fields.Integer(description="Of these, not due under the old period"),
        "additional_donors": fields.Integer(description="Of these, not due under the old period"),
        "spared_customers_open_prize": fields.Integer(),
    },
)
