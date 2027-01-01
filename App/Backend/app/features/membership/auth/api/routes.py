# ruff: noqa: E402
"""Authentication routes using Flask-RESTX Resource Classes."""

from flask import current_app, request
from flask_jwt_extended import get_jwt, jwt_required, verify_jwt_in_request
from flask_jwt_extended.exceptions import JWTExtendedException
from flask_restx import Namespace, Resource
from jwt.exceptions import PyJWTError

from app import limiter
from app.core.shared.common_models import error_model, message_model
from app.core.shared.exceptions import (
    AuthenticationError,
    PermissionError,
    ValidationError,
)
from app.core.shared.utils.validation import (
    validate_password_strength,
    validate_username,
)
from app.features.membership.auth.api.api_models import (
    login_model,
    login_response,
    refresh_response,
    register_model,
    register_response,
)
from app.features.membership.auth.api.auth_cookies import (
    decode_refresh_cookie_for_logout,
    error_clearing_refresh_cookie,
    error_keeping_cookies,
    json_clearing_refresh_cookie,
    json_with_refresh_cookie,
)
from app.features.membership.auth.api.refresh_rate_limit import refresh_limit
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.auth.domain.login_logging import (
    authenticate_and_log,
    log_privileged_login,
)
from app.features.membership.auth.domain.token_family import revoke_session_tokens
from app.features.membership.auth.domain.user_model import User
from app.features.membership.auth.domain.user_service import UserService
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_LOGIN,
    UsageEventService,
)

auth_ns = Namespace("auth", description="Authentication operations")


@auth_ns.route("/register")
class Register(Resource):
    """Handle user registration requests."""

    @auth_ns.doc("register_user")
    @auth_ns.expect(register_model, validate=True)
    @auth_ns.response(201, "User registered successfully", register_response)
    @auth_ns.response(400, "Validation error", error_model)
    @auth_ns.response(429, "Rate limit exceeded", error_model)
    @limiter.limit("5 per 15 minutes")  # same budget as /login (AT-348)
    def post(self):
        """Register a new user."""
        if not current_app.config.get("REGISTRATION_ENABLED", True):
            raise PermissionError("Registration is disabled", error_code="auth.registration_disabled")

        data = auth_ns.payload or {}
        username = validate_username(data.get("username", ""))
        password = data.get("password", "")
        email = data.get("email", "").strip()

        validate_password_strength(password)
        # No org context yet (AT-150 replaces this with invitations): dev/test registration
        # attaches to a single default org. REGISTRATION_ENABLED is off in production.
        default_org = Organization.get_or_create_default()
        user = UserService.create_user(
            username=username,
            email=email,
            password=password,
            organization_id=default_org.id,
        )
        tokens = AuthService.generate_tokens(user)
        body = {
            "message": "User created successfully",
            "access_token": tokens["access_token"],
            "user": {**user.to_dict(), "is_demo_org": user.is_in_demo_org(), "currency": user.get_currency(), "pwa_enabled": user.is_pwa_enabled()},
        }
        return json_with_refresh_cookie(body, 201, tokens["refresh_token"])


@auth_ns.route("/login")
class Login(Resource):
    """Handle user login requests."""

    @auth_ns.doc("login_user")
    @auth_ns.expect(login_model, validate=True)
    @auth_ns.response(200, "Login successful", login_response)
    @auth_ns.response(401, "Invalid credentials", error_model)
    @auth_ns.response(429, "Rate limit exceeded", error_model)
    @limiter.limit("5 per 15 minutes")
    def post(self):
        """Login user or super admin: access token in the body, refresh token as HttpOnly cookie."""
        data = auth_ns.payload or {}
        username = data.get("username", "").strip()
        password = data.get("password", "")
        org_slug = data.get("org_slug", "").strip() or None
        if not username or not password:
            raise ValidationError("Username and password are required", error_code="auth.credentials_required")

        principal = authenticate_and_log(username, password, org_slug)
        tokens = AuthService.generate_tokens(principal)
        principal_dict = principal.to_dict()
        if isinstance(principal, User):
            principal_dict["is_demo_org"] = principal.is_in_demo_org()
            principal_dict["currency"] = principal.get_currency()
            principal_dict["pwa_enabled"] = principal.is_pwa_enabled()
            UsageEventService.log(EVENT_LOGIN, principal.organization_id)
        body = {
            "message": "Login successful",
            "access_token": tokens["access_token"],
            "user": principal_dict,
        }
        response = json_with_refresh_cookie(body, 200, tokens["refresh_token"])
        log_privileged_login(principal)  # only once the login really succeeded (#1069)
        return response


@auth_ns.route("/refresh")
class RefreshToken(Resource):
    """Handle JWT token refresh requests (refresh token via HttpOnly cookie + CSRF header)."""

    @auth_ns.doc("refresh_token")
    @auth_ns.response(200, "Token refreshed successfully", refresh_response)
    @auth_ns.response(401, "Missing, invalid, revoked or expired refresh cookie / CSRF header", error_model)
    @auth_ns.response(429, "Rate limit exceeded", error_model)
    @refresh_limit()  # above jwt_required: refused before the refresh token is checked
    @jwt_required(refresh=True, locations=["cookies"])
    def post(self):
        """Rotate the refresh cookie and return a new access token.

        The presented refresh token is revoked and a fresh one set as cookie;
        presenting an already-rotated token fails with ``auth.token_revoked``.
        The ``X-CSRF-TOKEN`` header must equal the ``csrf_refresh_token`` cookie.
        """
        from app.core.shared.utils.auth import get_current_principal

        principal = get_current_principal()
        if not principal or (isinstance(principal, User) and not principal.is_active):
            return error_clearing_refresh_cookie(
                "User not found or inactive", error_code="auth.user_not_found_or_inactive"
            )

        try:
            tokens = AuthService.rotate_refresh_token(principal, get_jwt())
        except AuthenticationError as exc:
            reply = error_keeping_cookies if exc.error_code == "auth.token_revoked" else error_clearing_refresh_cookie  # race: keep winner cookies
            return reply(str(exc), exc.error_code)
        return json_with_refresh_cookie({"access_token": tokens["access_token"]}, 200, tokens["refresh_token"])


@auth_ns.route("/logout")
class Logout(Resource):
    """Handle user logout requests."""

    @auth_ns.doc("logout_user", security="jwt")
    @auth_ns.response(200, "Logout successful", message_model)
    @auth_ns.response(401, "No credentials, or CSRF header missing/invalid", error_model)
    def post(self):
        """Logout: revoke the presented tokens and their session family (``fid``), delete the cookies.

        Works with just the refresh cookie + ``X-CSRF-TOKEN`` (the in-memory
        access token may already have expired). An expired/invalid access
        token is ignored. A refresh cookie with a missing/wrong CSRF header
        is never revoked (a cross-site page cannot force a server-side
        logout) and the request gets a 401, but the cookies are deleted in
        that response anyway. The cookie's token is also left alone if its
        subject differs from the access token's (DSGVO-32-02 revocation is DB-backed).
        """
        access_claims = _optional_access_claims()
        if access_claims is None and not _has_refresh_cookie():
            raise AuthenticationError("Authorization token is missing", error_code="auth.token_missing")
        try:
            refresh_claims = decode_refresh_cookie_for_logout()
        except AuthenticationError as exc:
            # Reject only the revocation (a forged request must not log the user out
            # server-side), but still delete the cookies so a reload cannot silently
            # restore the session the user just tried to end.
            return error_clearing_refresh_cookie(str(exc), exc.error_code)
        if access_claims and refresh_claims and access_claims["sub"] != refresh_claims["sub"]:
            current_app.logger.warning("Logout with access token and refresh cookie of different subjects")
            refresh_claims = None

        revoke_session_tokens([claims for claims in (access_claims, refresh_claims) if claims])
        return json_clearing_refresh_cookie({"message": "Logout successful"})


def _has_refresh_cookie() -> bool:
    """Whether the request carries a refresh cookie (even an unusable one)."""
    return bool(request.cookies.get(current_app.config["JWT_REFRESH_COOKIE_NAME"]))


def _optional_access_claims() -> dict | None:
    """Return the Authorization-header access token's claims, or None if absent/expired/invalid/revoked."""
    try:
        verify_jwt_in_request(optional=True, locations=["headers"])
    except (JWTExtendedException, PyJWTError):
        return None
    claims = get_jwt()
    return claims or None


# Import profile_routes to register Profile and UsersList classes
from app.features.membership.auth.api import (
    profile_routes,  # noqa: F401
    user_password_routes,  # noqa: F401
    user_permission_routes,  # noqa: F401
    user_routes,  # noqa: F401
)
