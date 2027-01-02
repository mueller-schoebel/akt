"""Bulk generation of blank, customer-less winning numbers for print-shop export."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.shared.exceptions import (
    AlreadyExistsError,
    DatabaseError,
    ValidationError,
)
from app.features.membership.customer.domain.models import WinningNumber
from app.features.membership.customer.domain.winning_number_limit import (
    is_above_highest,
)
from app.features.membership.customer.domain.winning_number_lock import (
    raise_if_adding_locked,
)

# A generous ceiling for a once-a-season operator action — far more than any
# realistic Advent calendar edition needs, but low enough that a fat-fingered
# input (e.g. an extra zero) fails fast instead of building millions of ORM
# objects in memory for one oversized transaction.
_MAX_BULK_COUNT = 10_000


class WinningNumberBulkGenerationService:
    """Bulk-generates blank ticket numbers, before any customer is linked."""

    @staticmethod
    def generate_blank_numbers(
        session: Session, year: int, count: int
    ) -> list[WinningNumber]:
        """Create `count` blank winning numbers (1..count) for `year`.

        Meant to run once, before a season starts and before any calendars
        are sold — each row gets its own `claim_secret` (the model's
        default), no `customer_id` yet.

        Args:
            session: An already-resolved org-scoped session.
            year: The Advent-calendar year to generate numbers for.
            count: How many numbers to generate (numbered 1..count).

        Returns:
            The created `WinningNumber` rows, in number order.

        Raises:
            ValidationError: If `count` is outside `1..10_000`
                (`error_code="winning_number.bulk_count_invalid"`), or above
                the year's highest number
                (`error_code="winning_number.bulk_above_highest"`).
            AlreadyExistsError: If any of `1..count` already exists for
                `year` (`error_code="winning_number.bulk_already_generated"`)
                — a partial/duplicate run is far more likely to be an
                operator mistake than an intentional top-up.
            ValidationError: If `year` already has a draw
                (`error_code="winning_number.add_locked_after_draw"`, #965).
        """
        raise_if_adding_locked(year, session)

        if count < 1 or count > _MAX_BULK_COUNT:
            raise ValidationError(
                f"count must be between 1 and {_MAX_BULK_COUNT}",
                error_code="winning_number.bulk_count_invalid",
            )

        if is_above_highest(session, count, year):
            raise ValidationError(
                "count is above the highest number of the year",
                error_code="winning_number.bulk_above_highest",
            )

        existing = (
            session.query(WinningNumber.number)
            .filter(
                WinningNumber.year == year,
                WinningNumber.number.in_(range(1, count + 1)),
            )
            .first()
        )
        if existing is not None:
            raise AlreadyExistsError(
                "Winning numbers already exist for this year",
                error_code="winning_number.bulk_already_generated",
            )

        rows = [
            WinningNumber(customer_id=None, number=number, year=year)
            for number in range(1, count + 1)
        ]
        session.add_all(rows)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            # A concurrent second bulk-generate for the same year can pass
            # the existence check above and still lose the race here — the
            # `uix_winning_number_year` unique constraint is the real guard,
            # this check just gives the loser the same, more informative
            # error the winner's collision would have gotten instead of a
            # generic 500.
            if "uix_winning_number_year" in str(exc.orig):
                raise AlreadyExistsError(
                    "Winning numbers already exist for this year",
                    error_code="winning_number.bulk_already_generated",
                ) from exc
            raise DatabaseError(
                "Failed to bulk-generate winning numbers",
                error_code="winning_number.bulk_generation_failed",
            ) from exc

        return rows
