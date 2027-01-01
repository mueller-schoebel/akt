"""Donors whose prizes are all drawn on one day (``raffle_items_on_single_day``, #47).

All units of all prizes of such a donor form one implicit block. Pure functions
without database access, shared by the draw and the item and donor services.
"""

from collections.abc import Iterable
from typing import Any

from app.core.shared.exceptions import ValidationError


def has_common_day(ranges: Iterable[tuple[int, int]]) -> bool:
    """Return whether all inclusive ``(start, end)`` day ranges share a day."""
    pairs = list(ranges)
    return not pairs or max(start for start, _ in pairs) <= min(end for _, end in pairs)


def items_by_donator_day(items: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    """Group the draw items of switched donors by donor id; other items are left out."""
    groups: dict[int, list[dict[str, Any]]] = {}
    for item in items:
        donator_id = item.get("single_day_donator_id")
        if donator_id is not None:
            groups.setdefault(donator_id, []).append(item)
    return groups


def raise_if_donator_days_conflict(items: list[dict[str, Any]]) -> None:
    """Raise if a switched donor's prizes have no common day, before anything is drawn.

    Saving donors and prizes already checks this. The draw checks again, because
    a year that was drawn before the switch went on is not checked there and can
    still be drawn again.

    Raises:
        ValidationError: ``draw.donator_no_common_day`` with the donor ids in the
            message and the names in ``fields["donators"]`` only, because the
            message is logged.
    """
    conflicts = {
        donator_id: group[0].get("donator_name", "")
        for donator_id, group in items_by_donator_day(items).items()
        if not has_common_day((i["min_day"], i["max_day"]) for i in group)
    }
    if conflicts:
        raise ValidationError(
            f"The raffle periods of the items of donators {list(conflicts)} share no day.",
            fields={"donators": ", ".join(conflicts.values())},
            error_code="draw.donator_no_common_day",
        )


def donator_day_chunks(items: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Build one chunk per switched donor with all units of its items, and consume them.

    Each entry keeps its item's own day range; ``create_chunks`` intersects them.
    No ``block_id`` is set, because there is no ``Block`` row. Every unit still
    draws its own winning number. Mutates the given (already copied) items: their
    quantity becomes 0, so the later passes, including the one for
    ``raffle_as_single_block``, skip them (the donor switch takes precedence).
    """
    chunks: list[list[dict[str, Any]]] = []
    for group in items_by_donator_day(items).values():
        chunks.append(
            [
                {
                    "item_id": item["id"],
                    "quantity": item["quantity"],
                    "raffle_start_day": item["raffle_start_day"],
                    "raffle_end_day": item["raffle_end_day"],
                }
                for item in group
            ]
        )
        for item in group:
            item["quantity"] = 0
            item["block_assignments"] = []
    return chunks
