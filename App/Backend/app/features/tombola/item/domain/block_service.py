"""Block service for business logic related to blocks."""

from datetime import UTC, datetime
from typing import cast

from flask_sqlalchemy.pagination import SelectPagination
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import (
    AlreadyExistsError,
    DatabaseError,
    NotFoundError,
    ValidationError,
)
from app.core.shared.utils.like_escape import ilike_contains
from app.core.shared.utils.sorting import SortableFields, apply_sort
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.year_lock import year_has_draw_locked
from app.features.tombola.item.domain.block_model import Block

# AT-176: sortable by the fields exposed in the table (name, period).
BLOCK_SORTABLE_FIELDS: SortableFields = {
    "name": Block.name,
    "start_day": Block.start_day,
    "end_day": Block.end_day,
}


def _raise_if_current_year_drawn(action: str) -> None:
    """Raise ``block.locked_after_draw`` once the current calendar year has a draw.

    Checks the calendar year, not a block or item year, because blocks have
    no year. Intended (maintainer decision 2026-12-05, #965): a block is a
    draw-time-only grouping with no meaning after the draw. Locked check (#1048).
    """
    if year_has_draw_locked(datetime.now(UTC).year):
        raise ValidationError(
            "A draw has already been held for the current year. "
            f"Blocks can no longer be {action}.",
            error_code="block.locked_after_draw",
        )


class BlockService:
    """Service class for block-related operations."""

    @staticmethod
    def create_block(
        name: str,
        start_day: int = 1,
        end_day: int = 24,
        notes: str | None = None,
    ) -> Block:
        """Create a new block."""
        _raise_if_current_year_drawn("created")

        if not name or not name.strip():
            raise ValidationError("Block name is required", error_code="block.name_required")

        if not (1 <= start_day <= 24) or not (1 <= end_day <= 24):
            raise ValidationError("Start and end day must be between 1 and 24", error_code="block.day_range_invalid")

        if start_day > end_day:
            raise ValidationError("Start day must not be after the end day", error_code="block.day_range_order_invalid")

        session = get_current_org_session()
        existing = session.execute(
            select(Block).filter_by(name=name.strip())
        ).scalar_one_or_none()
        if existing:
            raise AlreadyExistsError(
                f"A block named '{name.strip()}' already exists",
                error_code="block.already_exists",
            )

        block = Block(
            name=name.strip(),
            start_day=start_day,
            end_day=end_day,
            notes=notes.strip() if notes else None,
        )
        session.add(block)

        try:
            session.commit()
        except IntegrityError as e:
            session.rollback()
            raise DatabaseError(f"Failed to create block: {str(e)}", error_code="block.create_failed") from e

        return block

    @staticmethod
    def get_block_by_id(block_id: int) -> Block | None:
        """Get block by ID."""
        return get_current_org_session().get(Block, block_id)

    @staticmethod
    def get_all_blocks(
        page: int = 1,
        per_page: int = 50,
        search: str | None = None,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> tuple[list[Block], int]:
        """Get all blocks with pagination, optional search and sort."""
        stmt = select(Block)

        if search:
            stmt = stmt.where(ilike_contains(Block.name, search))
        stmt = apply_sort(stmt, BLOCK_SORTABLE_FIELDS, sort_by, sort_order, default=Block.name)

        pagination = SelectPagination(
            select=stmt,
            session=get_current_org_session(),
            page=page,
            per_page=per_page,
            error_out=False,
        )

        return cast("list[Block]", pagination.items), pagination.total or 0

    @staticmethod
    def update_block(
        block_id: int,
        name: str | None = None,
        start_day: int | None = None,
        end_day: int | None = None,
        notes: str | None = None,
    ) -> Block:
        """Update an existing block."""
        session = get_current_org_session()
        block = session.get(Block, block_id)
        if not block:
            raise ValidationError(f"Block with ID {block_id} not found", error_code="block.not_found")
        _raise_if_current_year_drawn("edited")

        new_start_day = start_day if start_day is not None else block.start_day
        new_end_day = end_day if end_day is not None else block.end_day

        if not (1 <= new_start_day <= 24) or not (1 <= new_end_day <= 24):
            raise ValidationError("Start and end day must be between 1 and 24", error_code="block.day_range_invalid")

        if new_start_day > new_end_day:
            raise ValidationError("Start day must not be after the end day", error_code="block.day_range_order_invalid")

        # Validate compatibility with all currently assigned items
        for assignment in block.item_assignments:
            item = assignment.item
            if (
                item.raffle_start_day > new_start_day
                or item.raffle_end_day < new_end_day
            ):
                raise ValidationError(
                    f"Item '{item.name}' ({item.raffle_start_day}.12-{item.raffle_end_day}.12) "
                    f"is not compatible with the new block period ({new_start_day}.12-{new_end_day}.12).",
                    error_code="block.incompatible_item_period",
                )

        if name is not None:
            if not name.strip():
                raise ValidationError("Block name must not be empty", error_code="block.name_required")

            existing = session.execute(
                select(Block).filter(
                    Block.name == name.strip(), Block.id != block_id
                )
            ).scalar_one_or_none()
            if existing:
                raise AlreadyExistsError(
                    f"Another block named '{name.strip()}' already exists",
                    error_code="block.already_exists",
                )

            block.name = name.strip()

        block.start_day = new_start_day
        block.end_day = new_end_day

        if notes is not None:
            block.notes = notes.strip() if notes.strip() else None

        try:
            session.commit()
        except IntegrityError as e:
            session.rollback()
            raise DatabaseError(
                f"Failed to update block: {str(e)}",
                error_code="block.update_failed",
            ) from e

        return block

    @staticmethod
    def delete_block(block_id: int) -> None:
        """Delete a block, its item assignments, and unlink any draw assignments."""
        session = get_current_org_session()
        block = session.get(Block, block_id)
        if not block:
            raise NotFoundError(f"Block with ID {block_id} not found", error_code="block.not_found")
        _raise_if_current_year_drawn("deleted")

        # Draw assignments keep their historical record; only the block link is cleared.
        session.execute(
            update(DrawAssignment)
            .filter_by(block_id=block_id)
            .values(block_id=None)
        )

        session.delete(block)
        session.commit()
