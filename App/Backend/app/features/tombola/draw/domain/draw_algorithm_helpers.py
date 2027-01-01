"""Helper functions for Tombola draw algorithm chunking and scoring logic."""

from typing import Any

from app.features.tombola.draw.domain.draw_donator_day import donator_day_chunks
from app.features.tombola.draw.domain.draw_single_block import single_block_chunks


class DrawAlgorithmHelpers:
    """Helper class containing static utility methods for the draw algorithm."""

    @staticmethod
    def chunk_score(start_day: int, end_day: int, chunk: list[dict[str, Any]]) -> float:
        """Berechnet Score für Chunk-Priorisierung."""
        quantity = sum(item["quantity"] for item in chunk)
        return float(24 / (end_day - start_day + 1) * quantity)

    @staticmethod
    def create_chunks(  # noqa: C901
        items: list[dict[str, Any]], block_assignments: list[dict[str, Any]]
    ) -> list[list[dict[str, Any]]]:
        """Create chunks from items and block assignments.

        Returns:
            List[List[Dict]]: Sorted chunks (most difficult first).
        """
        chunks: list[list[dict[str, Any]]] = []

        # Kopie der Items erstellen um Original nicht zu verändern
        items_copy = []
        for item in items:
            items_copy.append(
                {
                    "id": item["id"],
                    "quantity": item["quantity"],
                    "raffle_start_day": item["raffle_start_day"],
                    "raffle_end_day": item["raffle_end_day"],
                    "block_assignments": item.get("block_assignments", []),
                    "raffle_as_single_block": item.get("raffle_as_single_block", False),
                    "single_day_donator_id": item.get("single_day_donator_id"),
                }
            )

        # First: the donor switch takes precedence over the item switch.
        chunks.extend(donator_day_chunks(items_copy))
        chunks.extend(single_block_chunks(items_copy))

        # Process block assignments first
        for item in items_copy:
            item_id = item["id"]
            item_quantity = item["quantity"]
            is_implicit_block = (
                item["raffle_as_single_block"] or item["single_day_donator_id"] is not None
            )

            for block in block_assignments:
                if block["item_id"] == item_id and not is_implicit_block:
                    created_new_chunk = False
                    for chunk in chunks:
                        if chunk[0].get("block_id") == block["block_id"]:
                            chunk.append(
                                {
                                    "item_id": item_id,
                                    "quantity": block["quantity"],
                                    "block_id": block["block_id"],
                                    "raffle_start_day": item["raffle_start_day"],
                                    "raffle_end_day": item["raffle_end_day"],
                                }
                            )
                            created_new_chunk = True
                            break
                    if not created_new_chunk:
                        chunks.append(
                            [
                                {
                                    "item_id": item_id,
                                    "quantity": block["quantity"],
                                    "block_id": block["block_id"],
                                    "raffle_start_day": item["raffle_start_day"],
                                    "raffle_end_day": item["raffle_end_day"],
                                }
                            ]
                        )
                    item_quantity -= block["quantity"]

            item["quantity"] = item_quantity

        # Now adjust raffle days in chunks
        for chunk in chunks:
            b_id = chunk[0].get("block_id")
            block_entry = next(
                (b for b in block_assignments if b["block_id"] == b_id), None
            ) if b_id is not None else None
            if block_entry and "start_day" in block_entry and "end_day" in block_entry:
                chunk[0]["raffle_start_day"] = block_entry["start_day"]
                chunk[0]["raffle_end_day"] = block_entry["end_day"]
            else:
                # Intersection of all entries' ranges.
                chunk[0]["raffle_start_day"] = max(
                    [1] + [e["raffle_start_day"] for e in chunk]
                )
                chunk[0]["raffle_end_day"] = min(
                    [24] + [e["raffle_end_day"] for e in chunk]
                )

        # Add standalone items (not in blocks)
        for item in items_copy:
            if item["quantity"] > 0:
                for _ in range(item["quantity"]):
                    chunks.append(
                        [
                            {
                                "item_id": item["id"],
                                "quantity": 1,
                                "raffle_start_day": item["raffle_start_day"],
                                "raffle_end_day": item["raffle_end_day"],
                            }
                        ]
                    )

        # Sort chunks by score descending (schwierigste zuerst)
        chunks_with_scores: list[dict[str, Any]] = []
        for chunk in chunks:
            score = DrawAlgorithmHelpers.chunk_score(
                chunk[0]["raffle_start_day"], chunk[0]["raffle_end_day"], chunk
            )
            chunks_with_scores.append({"chunk": chunk, "score": score})

        chunks_with_scores.sort(key=lambda x: x["score"], reverse=True)

        chunks_final: list[list[dict[str, Any]]] = []
        for entry in chunks_with_scores:
            chunks_final.append(entry["chunk"])

        return chunks_final

    @staticmethod
    def create_day_list(
        _items: list[dict[str, Any]],
        chunks: list[list[dict[str, Any]]],
        rng: Any = None,
    ) -> list[list[int]]:
        """Create list of available days with pre-reserved capacities.

        Each chunk reserves its full quantity on exactly one day within its
        own raffle_start_day/raffle_end_day range, always picking a
        least-loaded eligible day (ties broken randomly). Chunks are
        processed in the order given (create_chunks sorts hardest/most
        constrained first), so this greedily fills every day within reach
        before piling more onto an already-covered one — satisfying "Each
        day gets min. 1, max. N prizes" whenever there are enough chunks to
        cover their combined day range.

        Returns:
            List[List[int]]: [[1, capacity], [2, capacity], ..., [24, capacity]].
        """
        import random

        _rng = rng or random.SystemRandom()
        day_list = [[i, 0] for i in range(1, 25)]

        for chunk in chunks:
            start_day = chunk[0]["raffle_start_day"]
            end_day = chunk[0]["raffle_end_day"]
            quantity = sum(item["quantity"] for item in chunk)

            days_in_range = [
                index
                for index, day in enumerate(day_list)
                if start_day <= day[0] <= end_day
            ]
            min_capacity = min(day_list[index][1] for index in days_in_range)
            least_loaded_days = [
                index for index in days_in_range if day_list[index][1] == min_capacity
            ]

            chosen_index = _rng.choice(least_loaded_days)
            day_list[chosen_index][1] += quantity

        return day_list

    @staticmethod
    def get_available_days(
        start_day: int, end_day: int, day_list: list[list[int]], quantity: int
    ) -> list[int]:
        """Findet verfügbare Tage für Chunk innerhalb der Date-Range."""
        available_days_indexes = []
        for index, day in enumerate(day_list):
            if day[0] >= start_day and day[0] <= end_day and day[1] >= quantity:
                available_days_indexes.append(index)
        return available_days_indexes
