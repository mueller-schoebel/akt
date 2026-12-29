"""Mark and log claims made after the year's draw (#85).

Claiming a blank ticket stays allowed once the year has a draw, but it can
make the claimant a winner afterwards. Such a claim is therefore marked on
the ticket (``WinningNumber.late_claimed_at``, shown to the admins) and logs
``customer_claim.late``. Nothing else follows from the marker: it does not
withhold, reassign or approve a prize.

"Late" means that the year has a draw, not that the number won. A forced
re-draw leaves existing markers in place.
"""

from datetime import UTC, datetime

from flask import current_app
from sqlalchemy.orm import Session

from app.core.config.constants import LOG_EVENT_CUSTOMER_CLAIM_LATE
from app.features.membership.auth.domain.security_log_fields import (
    emit_safely,
    safe_slug,
)
from app.features.membership.customer.domain.models import WinningNumber
from app.features.tombola.draw.domain.year_lock import year_has_draw_locked


def mark_if_late(session: Session, winning_number: WinningNumber) -> bool:
    """Set ``late_claimed_at`` if the ticket's year already has a draw.

    Checks under the year's lock (#1048), so a draw cannot commit between
    this check and the claim. The caller commits.

    Args:
        session: The org session the claim runs in.
        winning_number: The blank ticket being claimed.

    Returns:
        Whether the claim is late.

    Raises:
        LockTimeoutError: ``draw.in_progress`` if a running draw holds the
            year longer than ``DB_LOCK_TIMEOUT_MS``.
    """
    if not year_has_draw_locked(winning_number.year, session):
        return False
    winning_number.late_claimed_at = datetime.now(UTC).replace(tzinfo=None)
    return True


def log_late_claim(org_slug: str, year: int, number: int) -> None:
    """Log ``customer_claim.late`` without personal data; never raises.

    Holds the ticket's year and number and the organization. The account and
    customer ids, email, client IP and claim secret are left out. The log
    filter would add the account id as ``user_id``; the explicit empty value
    keeps it out of this event. It still carries the ``request_id``, which
    the request's ``api.request`` line (with the account id) shares.

    Args:
        org_slug: The organization's public slug.
        year: The ticket's year.
        number: The ticket's winning number.
    """
    emit_safely(
        lambda: current_app.logger.info(
            "Winning number claimed after the draw",
            extra={
                "event": LOG_EVENT_CUSTOMER_CLAIM_LATE,
                "org_slug": safe_slug(org_slug),
                "year": year,
                "winning_number": number,
                "user_id": "",
            },
        ),
        LOG_EVENT_CUSTOMER_CLAIM_LATE,
    )
