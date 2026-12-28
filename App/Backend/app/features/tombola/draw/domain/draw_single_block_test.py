"""Tests for items drawn as one implicit block (``raffle_as_single_block``, AT-210)."""

import pytest

from app.features.tombola.draw.domain.draw_algorithm import DrawAlgorithm
from app.features.tombola.draw.domain.draw_algorithm_helpers import (
    DrawAlgorithmHelpers,
)


def _item(item_id, quantity, min_day=1, max_day=24, single=False, assignments=None):
    return {
        "id": item_id,
        "quantity": quantity,
        "min_day": min_day,
        "max_day": max_day,
        "raffle_as_single_block": single,
        "block_assignments": assignments or [],
    }


class TestCreateChunksSingleBlock:
    """create_chunks yields one chunk with all units for flagged items."""

    def _chunks(self, items):
        algo_items = [
            {
                "id": i["id"],
                "quantity": i["quantity"],
                "raffle_start_day": i["min_day"],
                "raffle_end_day": i["max_day"],
                "raffle_as_single_block": i["raffle_as_single_block"],
                "block_assignments": i["block_assignments"],
            }
            for i in items
        ]
        return DrawAlgorithmHelpers.create_chunks(algo_items, [])

    def test_flagged_item_is_one_chunk_with_all_units(self):
        chunks = self._chunks([_item(1, 5, 3, 9, single=True)])
        assert len(chunks) == 1
        assert chunks[0][0]["item_id"] == 1
        assert chunks[0][0]["quantity"] == 5
        assert (chunks[0][0]["raffle_start_day"], chunks[0][0]["raffle_end_day"]) == (3, 9)
        assert chunks[0][0].get("block_id") is None

    def test_unflagged_item_is_still_split_into_singles(self):
        chunks = self._chunks([_item(1, 5)])
        assert len(chunks) == 5

    def test_flagged_item_ignores_stale_block_assignments(self):
        item = _item(1, 4, single=True, assignments=[{"block_id": 9, "quantity": 2}])
        chunks = DrawAlgorithmHelpers.create_chunks(
            [
                {
                    "id": 1,
                    "quantity": 4,
                    "raffle_start_day": 1,
                    "raffle_end_day": 24,
                    "raffle_as_single_block": True,
                    "block_assignments": item["block_assignments"],
                }
            ],
            [{"id": 1, "block_id": 9, "item_id": 1, "quantity": 2}],
        )
        assert [sum(e["quantity"] for e in c) for c in chunks] == [4]


class TestDrawSingleBlock:
    """End-to-end algorithm properties."""

    @pytest.mark.parametrize("seed", range(10))
    def test_all_units_same_day_within_range(self, seed):
        items = [_item(1, 6, 5, 12, single=True)] + [_item(i, 1) for i in range(2, 30)]
        result = DrawAlgorithm(seed=seed).execute_draw(items, [], 5, 3, 1000)
        mine = [a for a in result["assignments"] if a["item_id"] == 1]
        assert len(mine) == 6
        assert len({a["day"] for a in mine}) == 1
        assert 5 <= mine[0]["day"] <= 12
        # Implicit block must never leak a block_id (FK to the blocks table).
        assert all(a["block_id"] is None for a in mine)

    def test_flagged_item_and_real_block_of_other_item_coexist(self):
        items = [
            _item(1, 3, 1, 24, single=True),
            _item(2, 2, assignments=[{"block_id": 1, "quantity": 2}]),
            _item(3, 2, assignments=[{"block_id": 1, "quantity": 2}]),
        ]
        blocks = [{"id": 1, "start_day": 1, "end_day": 24, "items": []}]
        for seed in range(10):
            result = DrawAlgorithm(seed=seed).execute_draw(items, blocks, 5, 3, 1000)
            assignments = result["assignments"]
            assert len(assignments) == 7
            single_days = {a["day"] for a in assignments if a["item_id"] == 1}
            block_days = {a["day"] for a in assignments if a["block_id"] == 1}
            assert len(single_days) == 1
            assert len(block_days) == 1
            assert sum(1 for a in assignments if a["block_id"] == 1) == 4

    def test_quantity_change_keeps_all_units_together(self):
        for quantity in (1, 2, 9):
            result = DrawAlgorithm(seed=1).execute_draw(
                [_item(1, quantity, single=True)], [], 5, 3, 1000
            )
            assert len(result["assignments"]) == quantity
            assert len({a["day"] for a in result["assignments"]}) == 1
