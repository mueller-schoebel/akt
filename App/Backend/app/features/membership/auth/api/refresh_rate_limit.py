"""Request limit of ``POST /api/auth/refresh``."""

from app import limiter
from app.core.shared.utils.client_rate_limit_key import client_rate_limit_key
from app.features.membership.auth.api.rate_limited_response import (
    rate_limited_response,
)

# Per client. One tab refreshes about every 15 minutes and on each page load; the
# budget leaves room for a whole team behind one shared address.
REFRESH_RATE_LIMIT = "60 per minute"


def refresh_limit():
    """Limit the refresh route per client.

    Place it above ``jwt_required``, so a request over the limit is refused
    before any token lookup.

    Returns:
        The decorator applying the limit.
    """
    return limiter.limit(REFRESH_RATE_LIMIT, key_func=client_rate_limit_key, on_breach=rate_limited_response)
