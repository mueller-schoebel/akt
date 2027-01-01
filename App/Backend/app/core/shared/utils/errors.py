"""Global API error handlers for Flask-RESTX namespaces and resources."""

import logging
from datetime import UTC, datetime
from typing import Any

from flask import current_app
from sqlalchemy.exc import DataError, SQLAlchemyError
from werkzeug.exceptions import HTTPException

from app.core.config.constants import LOG_EVENT_API_ERROR
from app.core.metrics.business_metrics import api_errors_total
from app.core.shared.exceptions import (
    AlreadyExistsError,
    AuthenticationError,
    DatabaseError,
    InvalidTypeError,
    NotFoundError,
    PermissionError,
    ValidationError,
)
from app.core.shared.utils.db_error_log import log_text
from app.core.shared.utils.request_body_limit import REQUEST_TOO_LARGE_ERROR_CODE


def build_error_body(payload: dict[str, Any], status_code: int) -> tuple[dict[str, Any], int]:
    """Add the ``status``/``timestamp`` fields common to every error response.

    Shared with the plain-Flask 404/405 handlers in ``app/__init__.py``
    (AT-179), so every error response has the same shape.

    Args:
        payload: Handler-specific body (``error``, ``message``, ``error_code``,
            plus optional extras like ``fields``).
        status_code: HTTP status code, also included in the body as ``status``.

    Returns:
        A ``(body, status_code)`` tuple ready to return from a Flask view.
    """
    return {
        **payload,
        "status": status_code,
        "timestamp": datetime.now(UTC).isoformat(),
    }, status_code


def _log_api_error(
    error: Exception, error_code: str, *, exc_info: bool = False
) -> None:
    """Log a domain error with the structured fields Splunk/Grafana correlate on.

    Args:
        error: The exception being handled.
        error_code: The stable error code carried on the API response.
        exc_info: Whether to attach the full traceback (5xx errors).
    """
    current_app.logger.log(
        logging.ERROR if exc_info else logging.WARNING,
        log_text(error),
        exc_info=exc_info,
        extra={"event": LOG_EVENT_API_ERROR, "error_code": error_code},
    )
    api_errors_total.labels(error_code=error_code).inc()


def _rollback_session() -> None:
    """Best-effort rollback of the shared session after a DB error (lazy import)."""
    try:
        from app import db
        db.session.rollback()
    except Exception:  # noqa: BLE001 - rollback must never mask the original error
        current_app.logger.debug("Session rollback in error handler failed", exc_info=True)


def _domain_error_response(
    error: Exception,
    default_error_code: str,
    status_code: int,
    *,
    message: str | None = None,
    exc_info: bool = False,
    extra: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], int]:
    """Shared body for every domain-exception handler below.

    Args:
        error: The exception being handled.
        default_error_code: Fallback error_code if ``error`` didn't carry one.
        status_code: HTTP status to respond with.
        message: Override for error/message text; defaults to ``str(error)``
            (used to avoid leaking internal DB error text).
        exc_info: Passed through to ``_log_api_error`` (5xx cases).
        extra: Extra fields to merge in (e.g. ValidationError's ``fields``).

    Returns:
        A ``(body, status_code)`` tuple, via ``build_error_body``.
    """
    error_code = getattr(error, "error_code", default_error_code)
    _log_api_error(error, error_code, exc_info=exc_info)
    text = message or str(error)
    body = {"error": text, "message": text, "error_code": error_code}
    if extra:
        body.update(extra)
    return build_error_body(body, status_code)


def register_api_error_handlers(api) -> None:  # noqa: C901
    """Register global error handlers on the Flask-RESTX Api instance.

    Args:
        api: The Flask-RESTX Api object.
    """

    def handle_authentication_error(error):
        return _domain_error_response(error, AuthenticationError.default_error_code, 401)

    def handle_validation_error(error):
        return _domain_error_response(
            error, ValidationError.default_error_code, 400,
            extra={"fields": getattr(error, "fields", {})},
        )

    def handle_not_found_error(error):
        return _domain_error_response(error, NotFoundError.default_error_code, 404)

    def handle_already_exists_error(error):
        return _domain_error_response(error, AlreadyExistsError.default_error_code, 409)

    def handle_permission_error(error):
        return _domain_error_response(error, PermissionError.default_error_code, 403)

    def handle_database_error(error):
        return _domain_error_response(
            error, DatabaseError.default_error_code, 500,
            message="A database operation failed.", exc_info=True,
        )

    @api.errorhandler(ValueError)
    def handle_value_error(error):
        """Handle ValueError and dispatch subclasses to specific handlers."""
        if isinstance(error, AlreadyExistsError):
            return handle_already_exists_error(error)
        if isinstance(error, NotFoundError):
            return handle_not_found_error(error)
        if isinstance(error, ValidationError):
            return handle_validation_error(error)
        if isinstance(error, DatabaseError):
            return handle_database_error(error)
        if isinstance(error, PermissionError):
            return handle_permission_error(error)
        if isinstance(error, AuthenticationError):
            return handle_authentication_error(error)
        # Bare ValueError = library/helper text: log only, never the body (F-9).
        return _domain_error_response(
            error, "validation_error", 400, message="The request is invalid.",
        )

    @api.errorhandler(AuthenticationError)
    def api_handle_authentication_error(error):
        return handle_authentication_error(error)

    @api.errorhandler(ValidationError)
    def api_handle_validation_error(error):
        return handle_validation_error(error)

    @api.errorhandler(NotFoundError)
    def api_handle_not_found_error(error):
        return handle_not_found_error(error)

    @api.errorhandler(AlreadyExistsError)
    def api_handle_already_exists_error(error):
        return handle_already_exists_error(error)

    @api.errorhandler(PermissionError)
    def api_handle_permission_error(error):
        return handle_permission_error(error)

    @api.errorhandler(InvalidTypeError)
    def handle_invalid_type_error(error):
        return _domain_error_response(error, InvalidTypeError.default_error_code, 400)

    @api.errorhandler(DatabaseError)
    def api_handle_database_error(error):
        return handle_database_error(error)

    @api.errorhandler(SQLAlchemyError)
    def handle_sqlalchemy_error(error):
        """Turn an uncaught DB error into a clean JSON response (keeps CORS).

        Avoids the raw-500 path that skips ``after_request`` and drops the CORS
        headers (AT-156). ``DataError`` (value too long) -> 400, else -> 500.
        """
        _rollback_session()
        if isinstance(error, DataError):
            return _domain_error_response(
                error, "validation.field_too_long", 400,
                message="A submitted value is invalid or too long.", exc_info=True,
            )
        return handle_database_error(error)

    @api.errorhandler(HTTPException)
    def handle_http_exception(error):
        """Handle standard HTTP exceptions (404, 405, 429, ...); a carried JSON response's fields win (#868)."""
        payload = {
            "error": error.name,
            "message": error.description or "An HTTP error occurred.",
            "error_code": REQUEST_TOO_LARGE_ERROR_CODE if error.code == 413 else f"http_{error.code}",
        }
        custom = getattr(error, "response", None)
        if custom is not None and custom.is_json and isinstance(custom.get_json(silent=True), dict):
            payload.update(custom.get_json())
        return build_error_body(payload, error.code)
