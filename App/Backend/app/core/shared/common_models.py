"""Common API models used across all endpoints."""

from flask_restx import fields

from app import api

# ===== Common Response Models =====
error_model = api.model(
    "Error",
    {
        "error": fields.String(
            description="Error message", example="Invalid credentials"
        )
    },
)

message_model = api.model(
    "Message",
    {
        "message": fields.String(
            description="Success message", example="Operation successful"
        )
    },
)

health_response = api.model(
    "HealthResponse",
    {"status": fields.String(description="Health status", example="healthy")},
)
