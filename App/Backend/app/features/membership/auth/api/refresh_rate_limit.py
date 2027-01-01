"""Request limit of ``POST /api/auth/refresh``."""

from flask import Response, current_app
from flask_limiter import RequestLimit

from app import limiter
from app.core.config.constants import LOG_EVENT_JWT_REFRESH_RATE_LIMITED
from app.core.shared.utils.client_rate_limit_key import client_rate_limit_key
from app.features.membership.auth.api.rate_limited_response import (
    rate_limited_response,
)
from app.features.membership.auth.domain.security_log_fields import (
    client_ip,
    emit_safely,
)
from app.features.membership.auth.domain.security_log_throttle import LogThrottle

# Per client and worker process. One tab refreshes about every 15 minutes and on each
# page load; the budget leaves room for a whole team behind one shared address.
# Known limit: the cookie is not read yet, so requests without one count as well.
REFRESH_RATE_LIMIT = "60 per minute"
LOG_THROTTLE = LogThrottle(window_seconds=60.0, max_keys=4096)


def log_refresh_rate_limited(limit: RequestLimit) -> Response:
    """Log the first refused request per client and minute, then answer 429 (an ``on_breach`` callback).

    The principal is unknown here, because the refresh token has not been checked.

    Returns:
        The 429 JSON response.
    """
    emit_safely(_write_rate_limited, LOG_EVENT_JWT_REFRESH_RATE_LIMITED)
    return rate_limited_response(limit)


def _write_rate_limited() -> None:
    # Throttled by the key of the limit itself, so one IPv6 network counts as one client.
    if not LOG_THROTTLE.allow(client_rate_limit_key()):
        return
    current_app.logger.warning(
        "Refresh refused by the rate limit",
        extra={
            "event": LOG_EVENT_JWT_REFRESH_RATE_LIMITED,
            "client_ip": client_ip(),
            "error_code": "auth.rate_limited",
        },
    )


def refresh_limit():
    """Limit the refresh route per client.

    Place it above ``jwt_required``, so a request over the limit is refused
    before the refresh token is checked. An access token sent along is still
    verified first, by the app's ``before_request`` hooks.

    Returns:
        The decorator applying the limit.
    """
    return limiter.limit(REFRESH_RATE_LIMIT, key_func=client_rate_limit_key, on_breach=log_refresh_rate_limited)
