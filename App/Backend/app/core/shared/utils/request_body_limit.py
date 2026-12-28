"""Per-route override of the global request-body size limit."""

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import Flask, request
from werkzeug.exceptions import RequestEntityTooLarge


def _error_payload(*, error: str, message: str, error_code: str) -> dict[str, str]:
    """Build the error body fields; keyword-only so the code stays a literal."""
    return {"error": error, "message": message, "error_code": error_code}


# Body for a request over MAX_CONTENT_LENGTH or a route's @request_body_limit.
# The code is written as an error_code="..." literal so that
# scripts/check_error_code_translations.py sees it; the Flask-RESTX
# HTTPException handler reuses REQUEST_TOO_LARGE_ERROR_CODE.
REQUEST_TOO_LARGE_PAYLOAD = _error_payload(
    error="Request Entity Too Large",
    message="The request body is larger than this endpoint accepts.",
    error_code="request.too_large",
)
REQUEST_TOO_LARGE_ERROR_CODE = REQUEST_TOO_LARGE_PAYLOAD["error_code"]


def request_body_limit(max_bytes: int) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Allow request bodies up to ``max_bytes`` on one route.

    The app-wide ``MAX_CONTENT_LENGTH`` stays small; real upload routes use
    this decorator to raise it for themselves only. A larger body is refused
    with 413 (``error_code`` ``request.too_large``) when the body is read.

    The limit must be set before anything reads the body, so apply the
    decorator to the view itself and do not read the body in an earlier
    ``before_request`` hook.

    Args:
        max_bytes: Largest accepted body in bytes, including multipart
            overhead.

    Returns:
        A decorator that sets ``request.max_content_length`` before calling
        the view.
    """

    def decorator(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            request.max_content_length = max_bytes
            return view(*args, **kwargs)

        return wrapper

    return decorator


def register_413_handler(app: Flask) -> None:
    """Answer a 413 outside Flask-RESTX with the shared error body and code.

    Flask-RESTX resources get the same code from the ``HTTPException``
    handler in ``register_api_error_handlers``.

    Args:
        app: The Flask application to register the handler on.
    """
    from app.core.shared.utils.errors import build_error_body

    @app.errorhandler(RequestEntityTooLarge)
    def handle_request_too_large(error: RequestEntityTooLarge):
        return build_error_body({**REQUEST_TOO_LARGE_PAYLOAD}, 413)
