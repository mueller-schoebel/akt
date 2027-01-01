"""Database query helper functions for retrieving items and blocks for a specific year."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.shared.db.org_context import get_current_org_session
from app.features.tombola.item.domain.block_model import Block
from app.features.tombola.item.domain.item_model import Item


def items_for_year(session: Session, year: int) -> list[dict[str, Any]]:
    """Get all items for the specified year, from an explicit session.

    Takes ``session`` explicitly (rather than resolving it via
    ``get_current_org_session()``) so it can also run outside a Flask
    request context — e.g. demo-org seeding, which doesn't have
    ``flask.g.org_session`` populated yet (AT-177).
    """
    items = (
        session.execute(
            select(Item).filter_by(year=year).options(joinedload(Item.donator))
        )
        .scalars()
        .all()
    )

    return [
        {
            "id": item.id,
            "quantity": item.quantity,
            "min_day": item.raffle_start_day,
            "max_day": item.raffle_end_day,
            "raffle_as_single_block": bool(item.raffle_as_single_block),
            # Set only while the donor's switch is on (#47); groups its items.
            "single_day_donator_id": item.donator_id
            if item.donator.raffle_items_on_single_day
            else None,
            "donator_name": item.donator.name,
            "block_assignments": [
                {"block_id": assignment.block_id, "quantity": assignment.quantity}
                for assignment in item.block_assignments
            ],
        }
        for item in items
    ]


def blocks_for_year(session: Session, year: int) -> list[dict[str, Any]]:
    """Get all blocks for the specified year, from an explicit session.

    See `items_for_year` for why ``session`` is an explicit parameter.
    """
    blocks = session.execute(select(Block)).scalars().all()

    result = []
    for block in blocks:
        block_items = []
        for assignment in block.item_assignments:
            if assignment.item.year == year:
                block_items.append(
                    {"item_id": assignment.item_id, "quantity": assignment.quantity}
                )

        if block_items:
            result.append(
                {
                    "id": block.id,
                    "start_day": block.start_day,
                    "end_day": block.end_day,
                    "items": block_items,
                }
            )

    return result


class DrawQueries:
    """Helper class containing query methods to prepare data for a draw.

    Thin wrappers around the module-level, explicit-session functions above,
    resolving the session from the current request's org context — for
    callers that run inside a request (see those functions' docstrings for
    why the split exists).
    """

    @staticmethod
    def get_items_for_year(year: int) -> list[dict[str, Any]]:
        """Get all items for the specified year."""
        return items_for_year(get_current_org_session(), year)

    @staticmethod
    def get_blocks_for_year(year: int) -> list[dict[str, Any]]:
        """Get all blocks for the specified year."""
        return blocks_for_year(get_current_org_session(), year)
