"""Query helper methods for items."""

from datetime import UTC, datetime
from typing import cast

from flask_sqlalchemy.pagination import SelectPagination
from sqlalchemy import or_, select

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.utils.like_escape import ilike_contains
from app.core.shared.utils.sorting import SortableFields, apply_sort
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.item.domain.item_model import Item

ITEM_SORTABLE_FIELDS: SortableFields = {
    "name": Item.name,
    "quantity": Item.quantity,
    "unit_price": Item.unit_price,
    "raffle_start_day": Item.raffle_start_day,
    "donator_name": Donator.name,
}


class ItemQueries:
    """Helper class containing read/query methods for items."""

    @staticmethod
    def get_item_by_id(item_id: int) -> Item | None:
        """Get item by ID."""
        return get_current_org_session().get(Item, item_id)

    @staticmethod
    def get_all_items(
        year: int | None = None,
        page: int = 1,
        per_page: int = 50,
        search: str | None = None,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> tuple[list[Item], int]:
        """Get all items with filtering, pagination, optional search and sort."""
        if year is None:
            year = datetime.now(UTC).year

        stmt = select(Item).filter_by(year=year)

        # donator_name sort/search both need the join; only add it once.
        needs_donator_join = search or sort_by == "donator_name"
        if needs_donator_join:
            stmt = stmt.join(Donator, Item.donator_id == Donator.id)

        if search:
            stmt = stmt.filter(
                or_(ilike_contains(Item.name, search), ilike_contains(Donator.name, search))
            )

        stmt = apply_sort(stmt, ITEM_SORTABLE_FIELDS, sort_by, sort_order, default=Item.name)

        pagination = SelectPagination(
            select=stmt,
            session=get_current_org_session(),
            page=page,
            per_page=per_page,
            error_out=False,
        )

        return cast("list[Item]", pagination.items), pagination.total or 0

    @staticmethod
    def get_items_by_donator(donator_id: int, year: int | None = None) -> list[Item]:
        """Get all items for a specific donator."""
        if year is None:
            year = datetime.now(UTC).year

        return cast(
            list[Item],
            get_current_org_session()
            .execute(
                select(Item)
                .filter_by(donator_id=donator_id, year=year)
                .order_by(Item.name)
            )
            .scalars()
            .all(),
        )
