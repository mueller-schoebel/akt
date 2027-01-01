"""Item service for business logic related to items."""

from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import DatabaseError, NotFoundError
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.year_lock import (
    raise_if_year_locked,
    year_has_draw_locked,
)
from app.features.tombola.item.domain.block_assignment_service import (
    BlockAssignmentService,
)
from app.features.tombola.item.domain.donator_single_day import (
    set_item_donator,
    validate_item_for_donator_day,
)
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.item.domain.item_queries import ItemQueries
from app.features.tombola.item.domain.item_validation import (
    apply_single_block_flag,
    assign_blocks,
    raise_if,
    validate_new_item_fields,
)


def _raise_if_year_drawn(year: int, action: str) -> None:
    """Raise ``item.locked_after_draw`` if ``year`` has a draw, under its year lock (#1048)."""
    raise_if_year_locked(
        year_has_draw_locked(year), action, error_code="item.locked_after_draw"
    )


class ItemService:
    """Service class for item-related operations."""

    @staticmethod
    def create_item(
        name: str,
        quantity: int,
        donator_id: int,
        unit_price: float,
        raffle_start_day: int = 1,
        raffle_end_day: int = 24,
        year: int | None = None,
        notes: str | None = None,
        block_assignments: list[dict] | None = None,
        raffle_as_single_block: bool = False,
    ) -> Item:
        """Create a new item. Raises ValidationError, NotFoundError, DatabaseError."""
        target_year = year if year is not None else datetime.now(UTC).year
        _raise_if_year_drawn(target_year, "created")
        validate_new_item_fields(
            name, quantity, unit_price, raffle_start_day, raffle_end_day
        )

        session = get_current_org_session()
        donator = session.get(Donator, donator_id)
        if not donator:
            raise NotFoundError(
                "Donator not found", error_code="donator.not_found"
            )

        item = Item(
            name=name.strip(),
            quantity=quantity,
            donator_id=donator_id,
            raffle_start_day=raffle_start_day,
            raffle_end_day=raffle_end_day,
            year=target_year,
            unit_price=unit_price,
            notes=notes.strip() if notes else None,
            raffle_as_single_block=bool(raffle_as_single_block),
        )
        session.add(item)
        session.flush()
        validate_item_for_donator_day(item)

        if block_assignments:
            assign_blocks(item, block_assignments)

        try:
            session.commit()
        except IntegrityError as e:
            session.rollback()
            raise DatabaseError(
                "Failed to create item", error_code="item.create_failed"
            ) from e
        return item

    @staticmethod
    def update_item(
        item_id: int,
        name: str | None = None,
        quantity: int | None = None,
        donator_id: int | None = None,
        raffle_start_day: int | None = None,
        raffle_end_day: int | None = None,
        unit_price: float | None = None,
        notes: str | None = None,
        block_assignments: list[dict[str, int]] | None = None,
        raffle_as_single_block: bool | None = None,
    ) -> Item:
        """Update an existing item. Raises ValidationError, NotFoundError, DatabaseError."""
        session = get_current_org_session()
        item = session.get(Item, item_id)
        if not item:
            raise NotFoundError(
                "Item not found", error_code="item.not_found"
            )
        _raise_if_year_drawn(item.year, "edited")

        apply_single_block_flag(item, raffle_as_single_block)
        # Before the quantity check: the new donor may remove block assignments.
        if donator_id is not None:
            donator = session.get(Donator, donator_id)
            if not donator:
                raise NotFoundError("Donator not found", error_code="donator.not_found")
            set_item_donator(item, donator)

        if name is not None:
            raise_if(not name.strip(), "Name must not be empty", code="item.name_required")
            item.name = name.strip()
        if quantity is not None:
            raise_if(quantity < 1, "Quantity must be at least 1", code="item.quantity_invalid")
            # When the request replaces the assignments, `assign_blocks` validates the
            # new total against the new quantity — checking the stale assignments here
            # would make it impossible to lower quantity and assignments together.
            raise_if(
                block_assignments is None and item.assigned_quantity > quantity,
                "New quantity is less than the already assigned quantity.",
                code="item.quantity_below_assigned",
            )
            item.quantity = quantity
        if raffle_start_day is not None:
            raise_if(
                not (1 <= raffle_start_day <= 24),
                "Start day must be between 1 and 24",
                code="item.day_range_invalid",
            )
            item.raffle_start_day = raffle_start_day
        if raffle_end_day is not None:
            raise_if(
                not (1 <= raffle_end_day <= 24),
                "End day must be between 1 and 24",
                code="item.day_range_invalid",
            )
            item.raffle_end_day = raffle_end_day

        raise_if(
            item.raffle_start_day > item.raffle_end_day,
            "Start day must be before or equal to end day",
            code="item.day_range_order_invalid",
        )
        validate_item_for_donator_day(item)

        if raffle_start_day is not None or raffle_end_day is not None:
            for assignment in item.block_assignments:
                BlockAssignmentService.validate_block_raffle_period_compatibility(
                    block_id=assignment.block_id,
                    new_item_start=item.raffle_start_day,
                    new_item_end=item.raffle_end_day,
                )

        if unit_price is not None:
            raise_if(
                unit_price < 0,
                "Unit price must not be negative",
                code="item.unit_price_negative",
            )
            item.unit_price = unit_price
        if notes is not None:
            item.notes = notes.strip() if notes.strip() else None

        if block_assignments is not None:
            assign_blocks(item, block_assignments, exclude_id=item_id)

        item.updated_at = datetime.now(UTC)
        try:
            session.commit()
        except IntegrityError as e:
            session.rollback()
            raise DatabaseError(
                "Failed to update item", error_code="item.update_failed"
            ) from e
        return item

    @staticmethod
    def delete_item(item_id: int) -> None:
        """Delete an item and all its block assignments."""
        session = get_current_org_session()
        item = session.get(Item, item_id)
        if not item:
            raise NotFoundError(
                "Item not found", error_code="item.not_found"
            )
        _raise_if_year_drawn(item.year, "deleted")
        session.delete(item)
        session.commit()

    get_item_by_id = staticmethod(ItemQueries.get_item_by_id)
    get_all_items = staticmethod(ItemQueries.get_all_items)
    get_items_by_donator = staticmethod(ItemQueries.get_items_by_donator)
    add_block_assignment = staticmethod(BlockAssignmentService.add_block_assignment)
    remove_block_assignment = staticmethod(
        BlockAssignmentService.remove_block_assignment
    )
