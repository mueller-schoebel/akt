"""Upper limit of a year's winning numbers.

The draw only uses 1 to ``YearMetadata.highest_ticket_number``, so a higher
number could never win. A year without settings, or with 0 (not set yet), has
no limit.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.shared.db.lock_timeout import lock_rows
from app.core.shared.exceptions import ValidationError
from app.features.membership.customer.domain.winning_number_model import WinningNumber
from app.features.tombola.year.domain.year_metadata_model import YearMetadata

MAX_LISTED_NUMBERS = 50


def is_above_highest(session: Session, number: int, year: int) -> bool:
    """Return whether ``number`` is above the year's highest number.

    Takes ``FOR SHARE`` on the year's settings, so the highest number cannot
    be lowered between this check and the caller's commit.

    Args:
        session: The org session the number is written in.
        number: The winning number (or the highest number of a batch).
        year: The tombola year.

    Raises:
        LockTimeoutError: ``year_metadata.busy`` if the settings are being
            changed longer than ``DB_LOCK_TIMEOUT_MS``.
    """
    rows = lock_rows(
        session,
        select(YearMetadata.highest_ticket_number)
        .where(YearMetadata.year == year)
        .with_for_update(read=True),
        error_code="year_metadata.busy",
        message="The year settings are being changed by another request.",
    )
    highest = rows[0] if rows else 0
    return bool(highest) and number > highest


def raise_if_above_highest(session: Session, number: int, year: int) -> None:
    """Raise if ``number`` is above the year's highest number (see ``is_above_highest``).

    Raises:
        ValidationError: ``winning_number.above_highest``.
        LockTimeoutError: ``year_metadata.busy``.
    """
    if is_above_highest(session, number, year):
        raise ValidationError(
            "The winning number is above the highest number of the year",
            error_code="winning_number.above_highest",
        )


def numbers_above_highest(session: Session, metadata: YearMetadata) -> list[int]:
    """List stored numbers above the year's highest number, ascending.

    Args:
        session: The org session.
        metadata: The year's settings.

    Returns:
        At most ``MAX_LISTED_NUMBERS`` numbers, assigned or blank.
    """
    if not metadata.highest_ticket_number:
        return []
    return list(
        session.scalars(
            select(WinningNumber.number)
            .where(
                WinningNumber.year == metadata.year,
                WinningNumber.number > metadata.highest_ticket_number,
            )
            .order_by(WinningNumber.number)
            .limit(MAX_LISTED_NUMBERS)
        )
    )
