"""Authentication-related API models."""

from flask_restx import fields

from app import api
from app.features.membership.auth.api.user_api_models import user_model

# ===== Registration Models =====
register_model = api.model(
    "Register",
    {
        "username": fields.String(
            required=True,
            description="Username (3-50 chars, alphanumeric + underscore)",
            example="max123",
            min_length=3,
            max_length=50,
        ),
        "email": fields.String(
            required=True, description="Valid email address", example="max@example.com"
        ),
        "password": fields.String(
            required=True,
            description="Password (min 8 chars, uppercase, lowercase, digit, special char)",
            example="SecurePass123!",
        ),
    },
)

register_response = api.model(
    "RegisterResponse",
    {
        "message": fields.String(
            description="Success message", example="User registered successfully"
        ),
        "access_token": fields.String(description="JWT access token (short-lived)"),
        "user": fields.Nested(user_model),
    },
)

# ===== Login Models =====
login_model = api.model(
    "Login",
    {
        "username": fields.String(
            required=True, description="Username", example="max123"
        ),
        "password": fields.String(
            required=True, description="Password", example="SecurePass123!"
        ),
        "org_slug": fields.String(
            required=False,
            description="Organization slug — omit to log in as Super Admin",
            example="mein-verein-ev",
        ),
    },
)

login_response = api.model(
    "LoginResponse",
    {
        "message": fields.String(
            description="Success message", example="Login successful"
        ),
        "access_token": fields.String(
            description="JWT access token (short-lived, keep in memory only). The refresh token is set as an HttpOnly cookie, never in the body."
        ),
        "user": fields.Nested(user_model),
    },
)

# ===== Token Models =====
token_response = api.model(
    "TokenResponse",
    {
        "access_token": fields.String(description="JWT access token"),
        "refresh_token": fields.String(
            description="JWT refresh token. Only returned in the body for non-cookie principals (customer accounts); organization users and super admins receive it exclusively as an HttpOnly cookie."
        ),
        "user": fields.Nested(user_model),
    },
)

refresh_response = api.model(
    "RefreshResponse",
    {"access_token": fields.String(description="New JWT access token")},
)

# ===== Profile Models =====
profile_response = api.model("ProfileResponse", {"user": fields.Nested(user_model)})

update_profile_model = api.model(
    "UpdateProfile",
    {
        "email": fields.String(
            description="New email address (optional)", example="newemail@example.com"
        ),
        "password": fields.String(
            description="New password (optional, min 8 chars)",
            example="NewSecurePass123!",
        ),
        "current_password": fields.String(
            required=True,
            description="Current password; required for every profile change (re-authentication)",
            example="OldSecurePass123!",
        ),
    },
)

update_profile_response = api.model(
    "UpdateProfileResponse",
    {
        "message": fields.String(
            description="Success message", example="Profile updated successfully"
        ),
        "user": fields.Nested(user_model),
        "access_token": fields.String(
            description="Only after a password change: a fresh token (all older ones are revoked, AT-348)"
        ),
    },
)

# ===== Admin Models =====
users_list_response = api.model(
    "UsersListResponse",
    {"users": fields.List(fields.Nested(user_model), description="List of all users")},
)
