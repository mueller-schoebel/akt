"""Lock on a tombola year's data once a draw exists for it (AT-146, #965).

Lives in the draw domain next to ``year_has_draw`` so that item, block
assignment, winning number and delivery method services can all use it
without importing each other.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.shared.db.lock_timeout import lock_rows
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import ValidationError
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_service import year_has_draw
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


def year_has_draw_locked(year: int, session: Session | None = None) -> bool:
    """Lock ``year`` against a draw, then return ``year_has_draw`` (#1048).

    For the year-lock guards (winning numbers, items, block assignments,
    blocks): a plain ``year_has_draw`` let a draw commit between the check
    and the guarded write. This takes ``FOR KEY SHARE`` on the year's
    ``year_metadata`` row first, as ``customer_drawn_years.lock_drawn_years``
    does (#1043), so:

    - a draw already running (it holds the row ``FOR UPDATE``) makes this
      wait; the check then runs after the draw's commit and sees it (READ
      COMMITTED: new statement, new snapshot);
    - a draw starting later waits until the caller commits or rolls back.

    ``FOR KEY SHARE`` blocks only the draw, not other guarded writes or
    edits of the year settings. The caller must not commit between this
    and its write. A year without ``year_metadata`` has no row to lock; a
    draw needs that row, so only metadata created *and* drawn inside the
    window slips through.

    Args:
        year: The tombola year.
        session: An org session; defaults to the current request's. The
            lock lasts until its transaction ends.

    Raises:
        LockTimeoutError: ``draw.in_progress`` if a running draw holds the
            row longer than ``DB_LOCK_TIMEOUT_MS`` (#1049).
    """
    session = session or get_current_org_session()
    lock_rows(
        session,
        select(YearMetadata.id)
        .where(YearMetadata.year == year)
        .with_for_update(read=True, key_share=True),
        error_code="draw.in_progress",
        message=f"A draw is running for year {year}.",
    )
    return year_has_draw(year, session)


def raise_if_year_locked(
    has_draw: bool,
    year: int,
    action: str,
    *,
    subject: str = "Prices",
    error_code: str = "item.locked_after_draw",
) -> None:
    """Raise if the given year already has a draw, so its data is locked.

    Args:
        has_draw: Result of ``year_has_draw_locked(year)``: the check runs
            under the year's ``year_metadata`` lock, so a concurrent draw
            cannot commit between it and the caller's write (#1048).
        year: The tombola year the changed record belongs to.
        action: English past participle for the message (``"created"``,
            ``"edited"``, ``"deleted"`` ...).
        subject: English plural noun for the message, e.g. ``"Winning numbers"``.
        error_code: The ``error_code`` the frontend translates.

    Raises:
        ValidationError: If ``has_draw`` is true.
    """
    if has_draw:
        raise ValidationError(
            f"A draw has already been held for year {year}. "
            f"{subject} can no longer be {action}.",
            error_code=error_code,
        )


def delivery_method_used_in_draw(year: int, name: str) -> bool:
    """Return whether a draw assignment of ``year`` names the delivery method ``name`` (#965).

    Assignments store the method by name, not by key, and carry no year of
    their own, so the year comes from their draw result.
    """
    return (
        get_current_org_session()
        .execute(
            select(DrawAssignment.id)
            .join(DrawResult, DrawAssignment.draw_result_id == DrawResult.id)
            .where(DrawResult.year == year, DrawAssignment.delivery_method == name)
            .limit(1)
        )
        .first()
        is not None
    )
