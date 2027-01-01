"""Shared 429 answer for rate-limited auth routes."""

from flask import Response, jsonify
from flask_limiter import RequestLimit


def rate_limited_response(_limit: RequestLimit) -> Response:
    """Answer an exceeded limit with 429 ``auth.rate_limited`` (an ``on_breach`` callback).

    The error code lets the SPA show a translated message instead of a raw
    limiter text, without changing how other routes' 429s are rendered.

    Returns:
        The 429 JSON response.
    """
    response = jsonify(error="Too many attempts", error_code="auth.rate_limited")
    response.status_code = 429
    return response
