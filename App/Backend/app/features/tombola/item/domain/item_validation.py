"""Validation helpers for item creation/update, including block assignment handling."""

from sqlalchemy import delete

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.features.tombola.item.domain.block_assignment_service import (
    BlockAssignmentService,
    raise_if_single_block,
)
from app.features.tombola.item.domain.block_model import Block
from app.features.tombola.item.domain.item_block_assignment_model import (
    ItemBlockAssignment,
)
from app.features.tombola.item.domain.item_model import Item


def raise_if(cond: bool, msg: str, code: str = "item.validation_error") -> None:
    """Raise a ValidationError with the given error_code if cond is True."""
    if cond:
        raise ValidationError(msg, error_code=code)


def validate_new_item_fields(
    name: str,
    quantity: int,
    unit_price: float,
    raffle_start_day: int,
    raffle_end_day: int,
) -> None:
    """Validate the core fields of a newly created item.

    Raises a ValidationError (with the matching ``error_code``) on the first
    invalid field: empty name, non-positive quantity, negative unit price, a
    day outside 1..24, or a start day after the end day.
    """
    raise_if(not name or not name.strip(), "Name is required", code="item.name_required")
    raise_if(quantity < 1, "Quantity must be at least 1", code="item.quantity_invalid")
    raise_if(
        unit_price < 0,
        "Unit price must not be negative",
        code="item.unit_price_negative",
    )
    raise_if(
        not (1 <= raffle_start_day <= 24) or not (1 <= raffle_end_day <= 24),
        "Start and end day must be between 1 and 24",
        code="item.day_range_invalid",
    )
    raise_if(
        raffle_start_day > raffle_end_day,
        "Start day must be before or equal to end day",
        code="item.day_range_order_invalid",
    )


def apply_single_block_flag(item: Item, flag: bool | None) -> None:
    """Set ``raffle_as_single_block``; switching it on removes manual block assignments."""
    if flag is None:
        return
    item.raffle_as_single_block = flag
    if flag:
        item.block_assignments.clear()


def assign_blocks(
    item: Item, assignments: list[dict], exclude_id: int | None = None
) -> None:
    """Replace an item's block assignments, validating quantity and raffle-period compatibility."""
    session = get_current_org_session()
    if assignments:
        raise_if_single_block(item)
    if exclude_id:
        session.execute(
            delete(ItemBlockAssignment).filter_by(item_id=item.id)
        )
    total = 0
    for data in assignments:
        bid, qty = data.get("block_id"), data.get("quantity", 1)
        raise_if(
            not bid or qty < 1,
            "Block assignment quantity must be at least 1",
            code="block_assignment.quantity_invalid",
        )
        if not session.get(Block, bid):
            raise NotFoundError(
                f"Block with ID {bid} not found", error_code="block.not_found"
            )
        total += qty
        raise_if(
            total > item.quantity,
            "Assigned quantity exceeds the available quantity"
            if exclude_id
            else f"Sum of block assignments ({total}) exceeds the item quantity ({item.quantity})",
            code="block_assignment.quantity_exceeds_item",
        )
        if bid is None:
            raise ValidationError(
                "Block assignment quantity must be at least 1",
                error_code="block_assignment.quantity_invalid",
            )
        BlockAssignmentService.validate_block_raffle_period_compatibility(
            block_id=bid,
            new_item_start=item.raffle_start_day,
            new_item_end=item.raffle_end_day,
        )
        session.add(ItemBlockAssignment(item_id=item.id, block_id=bid, quantity=qty))
    session.flush()
