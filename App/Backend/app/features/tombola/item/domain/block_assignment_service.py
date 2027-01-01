"""Service for managing block assignments and checking compatibility with blocks."""

from sqlalchemy.exc import IntegrityError

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import DatabaseError, NotFoundError, ValidationError
from app.features.tombola.draw.domain.year_lock import (
    raise_if_year_locked,
    year_has_draw_locked,
)
from app.features.tombola.item.domain.block_model import Block
from app.features.tombola.item.domain.donator_single_day import lock_donator
from app.features.tombola.item.domain.item_block_assignment_model import (
    ItemBlockAssignment,
)
from app.features.tombola.item.domain.item_model import Item


def raise_if_single_block(item: Item) -> None:
    """Raise if the item is in an implicit block, its donor's or its own (assignments are locked)."""
    if item.donator.raffle_items_on_single_day:
        raise ValidationError(
            "Block assignments are locked while all items of the donator are drawn on one day",
            error_code="donator.single_day_assignments_locked",
        )
    if item.raffle_as_single_block:
        raise ValidationError(
            "Block assignments are locked while the item is drawn as a single block",
            error_code="item.single_block_assignments_locked",
        )


def raise_if_assignments_locked(item: Item, action: str) -> None:
    """Raise if the item's year already has a draw (assignments are then frozen, #965)."""
    raise_if_year_locked(
        year_has_draw_locked(item.year),
        action,
        subject="Block assignments",
        error_code="block_assignment.locked_after_draw",
    )


class BlockAssignmentService:
    """Service class for item block assignment operations."""

    @staticmethod
    def check_raffle_period_overlap(
        start1: int, end1: int, start2: int, end2: int
    ) -> bool:
        """Check if two raffle periods have at least one overlapping day."""
        return start1 <= end2 and start2 <= end1

    @staticmethod
    def validate_block_raffle_period_compatibility(
        block_id: int,
        new_item_start: int,
        new_item_end: int,
    ) -> None:
        """Validate that a new item's raffle period covers the block's raffle period."""
        block = get_current_org_session().get(Block, block_id)
        if not block:
            raise NotFoundError("Block not found", error_code="block.not_found")

        if new_item_start > block.start_day or new_item_end < block.end_day:
            raise ValidationError(
                "The item's raffle period does not cover the period of the block.",
                error_code="block_assignment.period_incompatible",
            )

    @staticmethod
    def add_block_assignment(
        item_id: int, block_id: int, quantity: int
    ) -> ItemBlockAssignment:
        """Assign an item to a block with a specific quantity."""
        session = get_current_org_session()
        item = session.get(Item, item_id)
        if not item:
            raise NotFoundError("Item not found", error_code="item.not_found")

        block = session.get(Block, block_id)
        if not block:
            raise NotFoundError("Block not found", error_code="block.not_found")

        raise_if_assignments_locked(item, "added")
        lock_donator(item.donator_id)  # its switch locks assignments (#47)
        raise_if_single_block(item)

        if quantity < 1:
            raise ValidationError("Quantity must be at least 1", error_code="block_assignment.quantity_invalid")

        total_assigned = item.assigned_quantity + quantity
        if total_assigned > item.quantity:
            raise ValidationError(
                "Assignment would exceed the item quantity.",
                error_code="block_assignment.quantity_exceeds_item",
            )

        BlockAssignmentService.validate_block_raffle_period_compatibility(
            block_id=block_id,
            new_item_start=item.raffle_start_day,
            new_item_end=item.raffle_end_day,
        )

        assignment = ItemBlockAssignment(
            item_id=item_id, block_id=block_id, quantity=quantity
        )

        session.add(assignment)

        try:
            session.commit()
        except IntegrityError as e:
            session.rollback()
            raise DatabaseError(
                "Failed to create block assignment",
                error_code="block_assignment.create_failed",
            ) from e

        return assignment

    @staticmethod
    def remove_block_assignment(assignment_id: int) -> None:
        """Remove a block assignment."""
        session = get_current_org_session()
        assignment = session.get(ItemBlockAssignment, assignment_id)
        if not assignment:
            raise NotFoundError(
                "Block assignment not found",
                error_code="block_assignment.not_found",
            )

        raise_if_assignments_locked(assignment.item, "removed")

        session.delete(assignment)
        session.commit()
