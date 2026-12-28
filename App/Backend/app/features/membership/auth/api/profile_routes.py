"""User profile API routes using Flask-RESTX."""

from flask_jwt_extended import jwt_required
from flask_restx import Resource

from app import limiter
from app.core.shared.common_models import error_model
from app.core.shared.exceptions import (
    InvalidTypeError,
    NotFoundError,
    PermissionError,
    ValidationError,
)
from app.core.shared.utils.validation import validate_password_strength
from app.features.membership.auth.api.api_models import (
    profile_response,
    update_profile_model,
    update_profile_response,
)
from app.features.membership.auth.api.auth_cookies import json_with_refresh_cookie
from app.features.membership.auth.api.reauth_rate_limit import (
    REAUTH_RATE_LIMIT,
    REAUTH_RATE_LIMIT_SCOPE,
    log_reauth_rate_limited,
    reauth_rate_limit_key,
    submitted_current_password,
)
from app.features.membership.auth.api.routes import auth_ns
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.own_credentials_service import (
    update_own_credentials,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_queries import UserQueries
from app.features.membership.auth.domain.user_service import UserService


def _validate_new_email(email: str) -> None:
    """Reject a malformed new email with its own error code (not the generic ``validation_error``).

    Args:
        email: The requested new email.

    Raises:
        ValidationError: ``user.email_invalid`` if the format is invalid.
    """
    try:
        User.validate_email_format(email.strip())
    except ValueError as exc:
        raise ValidationError(str(exc), error_code="user.email_invalid") from exc


def _validate_new_password(password: str) -> None:
    """Reject a weak new password with its own error code (not the generic ``validation_error``).

    Args:
        password: The requested new password.

    Raises:
        ValidationError: ``user.password_too_long`` over 72 bytes,
            ``user.password_too_weak`` if it breaks the other password rules.
    """
    try:
        validate_password_strength(password)
    except ValidationError:
        raise  # already carries its own code (too weak or too long)
    except ValueError as exc:
        raise ValidationError(str(exc), error_code="user.password_too_weak") from exc


def _require_current_password(user: User) -> None:
    """Check the submitted ``current_password`` of the signed-in user.

    Args:
        user: The signed-in user.

    Raises:
        ValidationError: ``auth.reauth_required`` if no password was sent.
        PermissionError: ``auth.reauth_invalid`` if it is wrong or not a string.
    """
    try:
        current_password = submitted_current_password()
    except InvalidTypeError as exc:
        raise PermissionError("Current password is incorrect", error_code="auth.reauth_invalid") from exc
    if current_password is None:
        raise ValidationError("This action requires your current password", error_code="auth.reauth_required")
    if not user.check_password(current_password):
        raise PermissionError("Current password is incorrect", error_code="auth.reauth_invalid")


@auth_ns.route("/profile")
class Profile(Resource):
    """Handle user profile requests."""

    @auth_ns.doc("get_profile", security="jwt")
    @auth_ns.response(200, "User profile retrieved successfully", profile_response)
    @auth_ns.response(404, "User not found", error_model)
    @jwt_required()
    def get(self):
        """Get current user or super admin profile."""
        from app.core.shared.utils.auth import get_current_principal

        principal = get_current_principal()
        if not principal:
            raise NotFoundError("User not found", error_code="user.not_found")

        principal_dict = principal.to_dict()
        if isinstance(principal, User):
            principal_dict["is_demo_org"] = principal.is_in_demo_org()
            principal_dict["currency"] = principal.get_currency()
            principal_dict["pwa_enabled"] = principal.is_pwa_enabled()
        return {"user": principal_dict}, 200

    @auth_ns.doc("update_profile", security="jwt")
    @auth_ns.expect(update_profile_model)
    @auth_ns.response(200, "Profile updated successfully", update_profile_response)
    @auth_ns.response(400, "Validation error or current password missing", error_model)
    @auth_ns.response(403, "Current password wrong or shared demo organization", error_model)
    @auth_ns.response(409, "Email address already exists", error_model)
    @auth_ns.response(429, "Rate limit exceeded", error_model)
    @jwt_required()
    # Same budget as /login, per principal, shared with the re-auth-protected
    # user-management routes (#868). Every request is counted on entry (#867):
    # deducting only failures after the response would let N parallel guesses
    # all pass the pre-check while bcrypt is still running.
    @limiter.shared_limit(
        REAUTH_RATE_LIMIT,
        scope=REAUTH_RATE_LIMIT_SCOPE,
        key_func=reauth_rate_limit_key,
        on_breach=log_reauth_rate_limited,
    )
    def put(self):
        """Update current user profile; requires the current password (re-authentication).

        An access token alone must not be enough to change the login
        credentials: a password change bumps ``token_version`` and re-issues a
        refresh cookie, so a leaked short-lived token would otherwise become a
        permanent account takeover.
        """
        from app.core.shared.utils.auth import get_current_principal

        principal = get_current_principal()
        if principal is None:  # customer account token, see get_current_principal
            raise ValidationError("Customer account profiles cannot be updated here", error_code="auth.customer_profile_unsupported")
        if not isinstance(principal, User):
            raise ValidationError("Super admin profile updates are not supported here", error_code="auth.super_admin_profile_unsupported")

        current_user_id = principal.id
        user = UserQueries.get_user_by_id(current_user_id)
        if not user:
            raise NotFoundError("User not found", error_code="user.not_found")

        # The demo org's seeded admin is shared by every visitor: one password change
        # (token_version bump) would sign all of them out and lock them out (#954).
        UserService.reject_if_demo_org(user.organization_id)

        data = auth_ns.payload or {}
        if not data or ("email" not in data and "password" not in data):
            raise ValidationError("No change data provided", error_code="user.no_change_data")
        _require_current_password(user)

        for field in ("email", "password"):
            if field in data and not isinstance(data[field], str):
                raise ValidationError(f"'{field}' must be a string", error_code="validation_error")

        if "email" in data:
            _validate_new_email(data["email"])
        if "password" in data:
            _validate_new_password(data["password"])
        # One transaction for both changes (#867): a failing step leaves neither applied.
        user = update_own_credentials(
            current_user_id,
            email=data["email"].strip() if "email" in data else None,
            password=data.get("password"),
        )

        body = {
            "message": "Profile updated successfully",
            "user": {**user.to_dict(), "is_demo_org": user.is_in_demo_org(), "currency": user.get_currency(), "pwa_enabled": user.is_pwa_enabled()},
        }
        if "password" not in data:
            return body, 200
        # The password change revoked every token of this user (AT-348): keep
        # this session alive with a fresh access token and refresh cookie.
        tokens = AuthService.generate_tokens(user)
        return json_with_refresh_cookie({**body, "access_token": tokens["access_token"]}, 200, tokens["refresh_token"])
