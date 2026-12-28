"""Request-body size limit settings (F-5 of the 2026-12-05 security audit)."""

import os

from app.core.config.constants import DEFAULT_MAX_CONTENT_LENGTH_BYTES


class RequestLimitSettings:
    """Config mixin: the global request-body cap."""

    # Werkzeug answers a larger body with 413 (error_code request.too_large)
    # as soon as the body is read. Real upload routes raise the cap for
    # themselves with @request_body_limit(...), never globally.
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", str(DEFAULT_MAX_CONTENT_LENGTH_BYTES)))
