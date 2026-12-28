"""Draw lock for a year's winning numbers (#965).

Draw assignments reference winning numbers by value, so once a year has a
draw its numbers can no longer be added, removed or moved to another
customer.

The check runs under the year's ``year_metadata`` lock
(``year_has_draw_locked``, #1048): a running draw makes it wait and is then
seen, a later draw waits for the caller's commit.
"""

from sqlalchemy.orm import Session

from app.features.tombola.draw.domain.year_lock import (
    raise_if_year_locked,
    year_has_draw_locked,
)


def raise_if_number_locked(year: int, action: str = "removed") -> None:
    """Raise if the year already has a draw (draw assignments reference numbers by value, #965).

    Args:
        year: The winning number's year.
        action: English past participle for the message (``"removed"``,
            ``"reassigned"``).
    """
    raise_if_year_locked(
        year_has_draw_locked(year),
        year,
        action,
        subject="Winning numbers",
        error_code="winning_number.locked_after_draw",
    )


def raise_if_adding_locked(year: int, session: Session | None = None) -> None:
    """Raise if no winning number may be added to ``year`` because it has a draw (#965).

    A new number matching a drawn but unowned value would attach a winner
    after the draw, so customer, single and bulk adds are all locked.

    Args:
        year: The year the new number(s) belong to.
        session: Org session to check; defaults to the current request's.
    """
    raise_if_year_locked(
        year_has_draw_locked(year, session),
        year,
        "added",
        subject="Winning numbers",
        error_code="winning_number.add_locked_after_draw",
    )
