"""API models for the customer-account (Account Mode) endpoints."""

from flask_restx import Namespace, fields

customer_account_ns = Namespace(
    "customer-account",
    description="Public account registration/login and winning-number claims for the customer PWA",
)

register_model = customer_account_ns.model(
    "CustomerAccountRegister",
    {
        "email": fields.String(required=True, description="Login email"),
        "password": fields.String(required=True, description="Password (min. 8 characters)"),
        "first_name": fields.String(description="Optional first name"),
        "last_name": fields.String(description="Optional last name"),
    },
)

login_model = customer_account_ns.model(
    "CustomerAccountLogin",
    {
        "email": fields.String(required=True, description="Login email"),
        "password": fields.String(required=True, description="Password"),
    },
)

account_response = customer_account_ns.model(
    "CustomerAccountResponse",
    {
        "id": fields.String(description="Account id (UUID)"),
        "email": fields.String(description="Login email"),
        "first_name": fields.String(description="First name"),
        "last_name": fields.String(description="Last name"),
        "created_at": fields.DateTime(description="Creation timestamp"),
    },
)

# The refresh token is never in a body (#996): login/register/refresh set it as
# the HttpOnly cookie `customer_refresh_token` (see customer_auth_cookies.py).
auth_tokens_response = customer_account_ns.model(
    "CustomerAccountAuthTokens",
    {
        "access_token": fields.String(description="JWT access token"),
        "account": fields.Nested(account_response),
    },
)

session_refresh_response = customer_account_ns.model(
    "CustomerAccountSessionRefresh",
    {
        "access_token": fields.String(description="New JWT access token"),
        "account": fields.Nested(account_response),
    },
)

claim_model = customer_account_ns.model(
    "CustomerAccountClaim",
    {
        "claim_secret": fields.String(
            required=True, description="The UUID printed on the physical ticket"
        ),
        "winning_number": fields.Integer(
            description="The winning number printed on the physical ticket (HAP-22)"
        ),
        "preferred_delivery_method": fields.String(
            description="Optional preferred delivery method for this org (HAP-44)"
        ),
    },
)

claim_response = customer_account_ns.model(
    "CustomerAccountClaimResponse",
    {
        "number": fields.Integer(description="The claimed winning number"),
        "year": fields.Integer(description="The Advent-calendar year"),
    },
)

address_fields_model = customer_account_ns.model(
    "CustomerAccountAssignmentAddress",
    {
        "street": fields.String(description="Street and house number"),
        "city": fields.String(description="City"),
        "postal_code": fields.String(description="Postal/ZIP code"),
    },
)

assignment_response = customer_account_ns.model(
    "CustomerAccountAssignment",
    {
        "id": fields.Integer(description="Assignment id"),
        "status": fields.String(description="offen, problem, or verteilt"),
        "delivery_method": fields.String(description="Current delivery method"),
        "pending_change_request": fields.Raw(
            description="Unresolved proposed change, or null"
        ),
        "item_name": fields.String(description="Prize name"),
        "donor_name": fields.String(description="The donor's name, or null"),
        "winning_number": fields.Integer(description="The winning number"),
        "year": fields.Integer(description="The Advent-calendar year"),
        "address": fields.Nested(address_fields_model),
    },
)

cross_org_assignment_response = customer_account_ns.inherit(
    "CustomerAccountCrossOrgAssignment",
    assignment_response,
    {
        "organization_name": fields.String(description="The org this assignment belongs to"),
        "organization_slug": fields.String(description="The org's public slug"),
    },
)

assignment_change_model = customer_account_ns.model(
    "CustomerAccountAssignmentChange",
    {
        "delivery_method": fields.String(description="New preferred delivery method"),
        "street": fields.String(description="New street and house number"),
        "city": fields.String(description="New city"),
        "postal_code": fields.String(description="New postal/ZIP code"),
    },
)

contact_response = customer_account_ns.model(
    "CustomerAccountContact",
    {
        "email": fields.String(description="The account's login email, or null"),
        "first_name": fields.String(description="First name, or null"),
        "last_name": fields.String(description="Last name, or null"),
        "street": fields.String(description="Street and house number, or null"),
        "city": fields.String(description="City, or null"),
        "postal_code": fields.String(description="Postal/ZIP code, or null"),
        "pending_contact_change": fields.Raw(
            description="Unresolved proposed contact change, or null"
        ),
    },
)

contact_change_model = customer_account_ns.model(
    "CustomerAccountContactChange",
    {
        "first_name": fields.String(required=True, description="First name"),
        "last_name": fields.String(required=True, description="Last name"),
        "street": fields.String(required=True, description="Street and house number"),
        "city": fields.String(required=True, description="City"),
        "postal_code": fields.String(required=True, description="Postal/ZIP code"),
    },
)

notification_preferences_response = customer_account_ns.model(
    "CustomerAccountNotificationPreferences",
    {
        "notify_on_win": fields.Boolean(
            description='Whether the account receives the "you won" push'
        ),
        "notify_on_door_open": fields.Boolean(
            description='Whether the account receives the daily "new door open" push'
        ),
    },
)

notification_preferences_update_model = customer_account_ns.model(
    "CustomerAccountNotificationPreferencesUpdate",
    {
        "notify_on_win": fields.Boolean(
            description='New value of the "you won" toggle (omit to keep it)'
        ),
        "notify_on_door_open": fields.Boolean(
            description='New value of the "new door open" toggle (omit to keep it)'
        ),
    },
)

organization_summary_response = customer_account_ns.model(
    "CustomerAccountOrganizationSummary",
    {
        "name": fields.String(description="The organization's display name"),
        "slug": fields.String(description="The organization's public slug"),
        "claim_count": fields.Integer(description="Number of prizes claimed in this org"),
    },
)

org_data_deletion_response = customer_account_ns.model(
    "CustomerAccountOrgDataDeletionResponse",
    {
        "deleted": fields.Boolean(
            description="True if the Customer row in this org was hard-deleted"
        ),
        "anonymized": fields.Boolean(
            description=(
                "True if the Customer row was anonymized instead of deleted "
                "(a prize history exists and must be retained, GDPR Art. 17(3)(b))"
            )
        ),
        "account_deleted": fields.Boolean(
            description="True if the login was deleted too (no other org uses it)"
        ),
    },
)
