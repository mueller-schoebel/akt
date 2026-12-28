"""JWT error callbacks (expired/invalid/missing/CSRF/revoked) registered on the app at startup."""

from flask import jsonify, make_response, request
from flask_jwt_extended import unset_refresh_cookies
from flask_jwt_extended.exceptions import CSRFError

from app.core.config.constants import (
    LOG_EVENT_JWT_CSRF_INVALID,
    LOG_EVENT_JWT_PRINCIPAL_REJECTED,
    LOG_EVENT_JWT_REFRESH_REUSE,
    LOG_EVENT_JWT_TOKEN_EXPIRED,
    LOG_EVENT_JWT_TOKEN_INVALID,
    LOG_EVENT_JWT_TOKEN_MISSING,
    LOG_EVENT_JWT_TOKEN_REVOKED,
    TOKEN_TYPE_REFRESH,
)
from app.core.shared.utils.errors import build_error_body


def _clear_cookies(error_response):
    """Turn a ``(body, status)`` error tuple into a response that also deletes the refresh + CSRF cookies."""
    body, status = error_response
    response = make_response(jsonify(body), status)
    unset_refresh_cookies(response)
    return response


def _jwt_error_body(message: str, error_code: str):
    """Build the shared status/timestamp/error_code body for a JWT error response."""
    return build_error_body({"error": message, "message": message, "error_code": error_code}, 401)


def register_jwt_error_handlers(jwt, app) -> None:
    """Register custom JWT error handlers."""

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        extra = {"event": LOG_EVENT_JWT_TOKEN_EXPIRED, "jti": jwt_payload.get("jti"), "client_ip": request.remote_addr}
        app.logger.warning("Token expired", extra=extra)
        return _jwt_error_body("Token has expired", error_code="auth.token_expired")

    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        app.logger.warning(f"Invalid token: {error}", extra={"event": LOG_EVENT_JWT_TOKEN_INVALID, "client_ip": request.remote_addr})
        # PyJWT's text ("Signature verification failed", alg names) stays in the log only (F-9).
        return _jwt_error_body("Invalid token", error_code="auth.token_invalid")

    @jwt.unauthorized_loader
    def missing_token_callback(error):
        app.logger.warning(f"Missing token: {error}", extra={"event": LOG_EVENT_JWT_TOKEN_MISSING, "client_ip": request.remote_addr})
        return _jwt_error_body("Authorization token is missing", error_code="auth.token_missing")

    @app.errorhandler(CSRFError)
    def csrf_error_callback(error):
        app.logger.warning("CSRF failed: %s", error, extra={"event": LOG_EVENT_JWT_CSRF_INVALID, "client_ip": request.remote_addr})
        return _jwt_error_body("CSRF token missing or invalid", error_code="auth.csrf_invalid")

    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        app.logger.warning(
            "Token revoked",
            extra={"event": LOG_EVENT_JWT_TOKEN_REVOKED, "jti": jwt_payload.get("jti"), "client_ip": request.remote_addr},
        )
        if jwt_payload.get("type") == TOKEN_TYPE_REFRESH:
            # A rotated-out/logged-out refresh token is being replayed: the cookie
            # may have been stolen. Log distinctly for alerting and drop the dead cookies.
            error = _jwt_error_body("Token has been revoked", error_code="auth.token_revoked")
            # A customer-portal refresh token here sits in the wrong (admin) cookie and is rejected anyway;
            # its own reuse handling runs only in /account/session/refresh (#996).
            if jwt_payload.get("principal_type"):
                from app.features.membership.auth.domain.security_log_fields import (
                    client_ip,
                    principal_type_of,
                )

                app.logger.warning(
                    "Revoked refresh token presented",
                    # Same fields as handle_refresh_reuse (#1069), so the R3 alert sees one shape;
                    # the family is only reported here, it is not revoked on this path.
                    extra={
                        "event": LOG_EVENT_JWT_REFRESH_REUSE,
                        "jti": jwt_payload.get("jti"),
                        "family_id": jwt_payload.get("fid"),
                        "principal_type": principal_type_of(jwt_payload),
                        "client_ip": client_ip(),
                    },
                )
                return error
            # Detect reuse of a rotated-out token: revokes the session family (AT-326).
            from app.features.membership.auth.domain.token_family import (
                handle_refresh_reuse,
            )

            # In the multi-tab grace window the successor cookie is valid: don't delete it.
            return error if handle_refresh_reuse(jwt_payload) else _clear_cookies(error)
        return _jwt_error_body("Token has been revoked", error_code="auth.token_revoked")

    @jwt.user_lookup_error_loader
    def user_lookup_error_callback(jwt_header, jwt_payload):
        # AT-348: principal deleted/deactivated, org soft-deleted, or token predates a revoke-all.
        from app.core.shared.utils.principal_lookup import rejection_reason

        message, error_code = rejection_reason()
        extra = {"event": LOG_EVENT_JWT_PRINCIPAL_REJECTED, "jti": jwt_payload.get("jti"), "error_code": error_code, "client_ip": request.remote_addr}
        app.logger.warning("Token principal rejected", extra=extra)
        error = _jwt_error_body(message, error_code=error_code)
        # Org/super-admin refresh tokens live in a cookie: the session is over, drop it.
        is_cookie_refresh = jwt_payload.get("type") == TOKEN_TYPE_REFRESH and not jwt_payload.get("principal_type")
        return _clear_cookies(error) if is_cookie_refresh else error
