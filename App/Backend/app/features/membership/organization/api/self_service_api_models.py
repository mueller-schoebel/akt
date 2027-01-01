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

organization_retention_preview = api.model(
    "OrganizationRetentionPreview",
    {
        "shortened": fields.Boolean(description="At least one period gets shorter"),
        "affected_customers": fields.Integer(description="Customers due under the new periods"),
        "affected_donors": fields.Integer(description="Donors due under the new periods"),
        "spared_customers_open_prize": fields.Integer(),
    },
)
