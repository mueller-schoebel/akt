"""Chunk building for items drawn as one implicit block (``raffle_as_single_block``, AT-210)."""

from typing import Any


def single_block_chunks(items: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Build one chunk per flagged item holding all its units, and consume them.

    All units are drawn on one day; each unit still draws its own winning
    number (it is not the same winner). The chunk carries the item's own day range. No ``block_id`` is set: there
    is no ``Block`` row, and draw assignments hold a foreign key to blocks.
    Mutates the given (already copied) items: their quantity becomes 0 and any
    block assignments are dropped, so the later block/singles passes skip them.
    """
    chunks: list[list[dict[str, Any]]] = []
    for item in items:
        if not item["raffle_as_single_block"]:
            continue
        if item["quantity"] > 0:
            chunks.append(
                [
                    {
                        "item_id": item["id"],
                        "quantity": item["quantity"],
                        "raffle_start_day": item["raffle_start_day"],
                        "raffle_end_day": item["raffle_end_day"],
                    }
                ]
            )
        item["quantity"] = 0
        item["block_assignments"] = []
    return chunks
