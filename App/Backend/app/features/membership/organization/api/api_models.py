"""Organization lifecycle API models (Super Admin only)."""

from flask_restx import fields

from app import api
from app.features.membership.auth.api.user_api_models import user_model

# ===== Stats Model =====
organization_stats_model = api.model(
    "OrganizationStats",
    {
        "user_count": fields.Integer(
            description="Number of Users scoped to this organization", example=3
        ),
        "item_count": fields.Integer(
            description="Number of distinct prizes (items) across all years", example=42
        ),
        "prize_units": fields.Integer(
            description="Number of individual prizes (sum of item quantities) across all years",
            example=120,
        ),
        "donor_count": fields.Integer(
            description="Number of donators", example=10
        ),
        "customer_count": fields.Integer(
            description="Number of customers", example=25
        ),
        "total_item_value": fields.Float(
            description="Sum of unit_price * quantity across all items",
            example=1234.56,
        ),
        "years": fields.List(
            fields.Integer, description="Distinct years with items present"
        ),
    },
)

# ===== Platform Stats Model (HAP-30) =====
platform_stats_response = api.model(
    "PlatformStats",
    {
        "total_customer_accounts": fields.Integer(
            description="Global count of registered CustomerAccounts (PWA logins)",
            example=250,
        ),
        "cross_org_customer_rate": fields.Float(
            description="Fraction (0-1) of accounts linked to a Customer row in more than one active organization",
            example=0.12,
        ),
        "active_web_push_subscribers": fields.Integer(
            description="Global count of active Web Push subscriptions",
            example=180,
        ),
    },
)

usage_stats_response = api.model(
    "UsageStats",
    {
        "active_organizations": fields.Integer(
            description="Live non-demo organizations with at least one usage event in the retention window",
            example=12,
        ),
        "events_by_type": fields.Raw(
            description="Event count per event_type (e.g. draw.started), demo organizations excluded",
            example={"draw.started": 12, "item.created": 340, "auth.login": 950},
        ),
        "draws_per_month": fields.List(
            fields.Raw(),
            description="draw.started counts for the last 12 calendar months, oldest first, 0 filled, no demo orgs",
            example=[{"month": "2026-08", "count": 3}],
        ),
        "organization_states": fields.Nested(
            api.model(
                "OrganizationStates",
                {
                    "created": fields.Integer(description="Non-demo orgs, live or soft-deleted", example=14),
                    "active": fields.Integer(description="Live non-demo orgs with a usage event in 12 months", example=12),
                    "soft_deleted": fields.Integer(description="Non-demo orgs in the restore window", example=1),
                    "demo": fields.Integer(description="Demo orgs, not part of the other figures", example=1),
                },
            ),
            description="Organization counts per state; demo organizations only in `demo`",
        ),
    },
)

# ===== Organization Models =====
organization_response = api.model(
    "Organization",
    {
        "id": fields.String(readonly=True, description="Organization UUID"),
        "name": fields.String(description="Display name", example="Mein Verein e.V."),
        "slug": fields.String(
            description="URL-safe, globally-unique slug used for login",
            example="mein-verein-ev",
        ),
        "created_at": fields.DateTime(
            readonly=True, description="Creation timestamp"
        ),
        "deleted_at": fields.DateTime(
            readonly=True,
            description="Soft-delete timestamp; null means active",
            allow_null=True,
        ),
        "stats": fields.Nested(
            organization_stats_model,
            description="Live-computed aggregate stats (list endpoint only)",
            skip_none=True,
        ),
        "pwa_enabled": fields.Boolean(
            description="Whether the customer-facing PWA is reachable for this organization (HAP-49)"
        ),
        "xlsx_import_override": fields.Boolean(
            description="Excel-import override (list endpoint only); null means the global setting applies",
            allow_null=True,
        ),
    },
)

organization_pwa_enabled_update = api.model(
    "OrganizationPwaEnabledUpdate",
    {
        "enabled": fields.Boolean(
            required=True, description="New pwa_enabled value", example=True
        ),
    },
)

organization_pwa_enabled_response = api.model(
    "OrganizationPwaEnabledResponse",
    {
        "pwa_enabled": fields.Boolean(description="The organization's updated pwa_enabled value"),
    },
)

organization_xlsx_import_update = api.model(
    "OrganizationXlsxImportUpdate",
    {
        "enabled": fields.Boolean(
            required=True,
            description="true or false overrides the global setting, null follows it",
            example=True,
        ),
    },
)

organization_xlsx_import_override = api.model(
    "OrganizationXlsxImportOverride",
    {
        "xlsx_import_override": fields.Boolean(description="The organization's stored override, or null"),
    },
)

organization_create_model = api.model(
    "OrganizationCreate",
    {
        "name": fields.String(
            required=True, description="Display name", example="Mein Verein e.V."
        ),
        "slug": fields.String(
            required=True,
            description="URL-safe, globally-unique slug",
            example="mein-verein-ev",
        ),
        "admin_username": fields.String(
            required=True,
            description="Username for the org's first Org Admin",
            example="admin",
        ),
        "admin_email": fields.String(
            required=True,
            description="Email for the org's first Org Admin",
            example="admin@mein-verein.example",
        ),
    },
)

organization_slug_availability_response = api.model(
    "OrganizationSlugAvailability",
    {
        "available": fields.Boolean(
            description="Whether the slug is free to use for a new organization"
        ),
    },
)

organization_create_response = api.model(
    "OrganizationCreateResponse",
    {
        "organization": fields.Nested(organization_response),
        "admin": fields.Nested(user_model),
        "temp_password": fields.String(
            description=(
                "Randomly generated password for the first Org Admin — "
                "shown exactly once, never persisted or re-fetchable"
            ),
            example="Xk9-aB3_dE7fGh2i",
        ),
    },
)
