"""User-related API models."""

from flask_restx import fields

from app import api

# ===== User Model =====
user_model = api.model(
    "User",
    {
        "id": fields.Integer(readonly=True, description="User ID"),
        "username": fields.String(
            required=True, description="Username", example="max123"
        ),
        "email": fields.String(
            required=True, description="Email address", example="max@example.com"
        ),
        "role": fields.String(
            description="User role (user/admin)", example="user"
        ),
        "is_active": fields.Boolean(description="Account active status", example=True),
        "permissions": fields.List(
            fields.String,
            description="Granted feature keys (AT-166)",
            example=["items", "draws"],
        ),
        "created_at": fields.DateTime(
            readonly=True, description="Account creation timestamp"
        ),
    },
)

user_create_model = api.model(
    "UserCreate",
    {
        "username": fields.String(
            required=True, description="Username", example="max123"
        ),
        "email": fields.String(
            required=True, description="Email address", example="max@example.com"
        ),
        "password": fields.String(
            required=True, description="Password", example="SecurePassword123!"
        ),
        "role": fields.String(
            required=False, description="Role", default="user", example="user"
        ),
        "current_password": fields.String(
            required=False,
            description="Calling admin's current password; required for role admin (#868)",
            example="AdminPass123!",
        ),
    },
)

user_update_model = api.model(
    "UserUpdate",
    {
        "email": fields.String(
            required=False, description="Email address", example="max@example.com"
        ),
        "role": fields.String(required=False, description="Role", example="user"),
        "is_active": fields.Boolean(
            required=False, description="Account active status", example=True
        ),
        "current_password": fields.String(
            required=False,
            description="Calling admin's current password; required for promoting, demoting or deactivating an admin or changing another admin's email (#868, #991)",
            example="AdminPass123!",
        ),
    },
)

user_reset_password_model = api.model(
    "UserResetPassword",
    {
        "password": fields.String(
            required=True, description="New Password", example="NewSecurePassword123!"
        ),
        "current_password": fields.String(
            required=False,
            description="Calling admin's current password; required for resetting an admin's password (#868)",
            example="AdminPass123!",
        ),
    },
)

user_permissions_update_model = api.model(
    "UserPermissionsUpdate",
    {
        "features": fields.List(
            fields.String,
            required=True,
            description="Full target list of grant keys '<feature>:<read|write>' (AT-353)",
            example=["items:read", "items:write", "draws:read"],
        ),
        "current_password": fields.String(
            required=False,
            description="Calling admin's current password; required when the list grants anything new (#991)",
            example="AdminPass123!",
        ),
    },
)

user_permissions_response = api.model(
    "UserPermissionsResponse",
    {
        "message": fields.String(description="Result message"),
        "permissions": fields.List(
            fields.String, description="The user's granted features after the update"
        ),
    },
)
