"""Request limits of the export routes."""

from flask_jwt_extended import get_jwt

from app import limiter
from app.features.membership.auth.api.rate_limited_response import (
    rate_limited_response,
)
from app.features.membership.auth.domain.security_log_fields import principal_type_of

# Shared by the exports of one person's data.
EXPORT_RATE_LIMIT = "10 per minute"

# Per user and worker process, for all year exports together. A full set is eight files
# (five sheets, their ZIP, the print-shop sheet, the QR ZIP). Organizers repeat it while
# they correct data before a draw, so the budget covers two full sets per minute, and
# there is no longer window that could lock them out on that day.
YEAR_EXPORT_RATE_LIMIT = "20 per minute"


def year_export_rate_limit_key() -> str:
    """Return the key of the calling user, so a team behind one address does not share a budget.

    User ids repeat across organizations and principal types, so both are part of the key.

    Returns:
        The key, built from the verified JWT claims.
    """
    claims = get_jwt()
    return f"{principal_type_of(claims)}:{claims.get('organization_id')}:{claims['sub']}"


# Place it below the permission decorators: the key needs the verified JWT, and a
# request without permission must not use the budget.
limit_year_exports = limiter.shared_limit(
    YEAR_EXPORT_RATE_LIMIT,
    scope="year-export",
    key_func=year_export_rate_limit_key,
    on_breach=rate_limited_response,
)
