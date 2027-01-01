"""Tests for donors whose prizes are all drawn on one day (``raffle_items_on_single_day``, #47).

Randomness is seeded through ``DrawAlgorithm(seed=...)``; the tests assert
properties over many seeds, never one exact result.
"""

from collections import Counter

import pytest

from app.core.shared.exceptions import ValidationError
from app.features.tombola.draw.domain.draw_algorithm import DrawAlgorithm
from app.features.tombola.draw.domain.draw_algorithm_helpers import DrawAlgorithmHelpers
from app.features.tombola.draw.domain.draw_donator_day import (
    raise_if_donator_days_conflict,
)

DONATOR = 7


def _item(item_id, quantity, days=(1, 24), donator=None, single=False, assignments=None):
    return {
        "id": item_id,
        "quantity": quantity,
        "min_day": days[0],
        "max_day": days[1],
        "raffle_as_single_block": single,
        "single_day_donator_id": donator,
        "block_assignments": assignments or [],
    }


def _draw(seed, items, blocks=(), doubles=5, triples=3, highest=1000):
    result = DrawAlgorithm(seed=seed).execute_draw(items, list(blocks), doubles, triples, highest)
    return result["assignments"]


class TestCreateChunks:
    """create_chunks yields one chunk per flagged donor."""

    def _chunks(self, items, block_assignments=()):
        algo_items = [
            {**i, "raffle_start_day": i["min_day"], "raffle_end_day": i["max_day"]} for i in items
        ]
        return DrawAlgorithmHelpers.create_chunks(algo_items, list(block_assignments))

    def test_one_chunk_over_all_items_with_intersected_range(self):
        chunks = self._chunks(
            [_item(1, 5, (3, 12), DONATOR), _item(2, 2, (8, 20), DONATOR), _item(3, 1, (1, 10), DONATOR)]
        )
        assert len(chunks) == 1
        assert {e["item_id"]: e["quantity"] for e in chunks[0]} == {1: 5, 2: 2, 3: 1}
        assert (chunks[0][0]["raffle_start_day"], chunks[0][0]["raffle_end_day"]) == (8, 10)
        assert all(e.get("block_id") is None for e in chunks[0])

    def test_each_flagged_donor_gets_its_own_chunk(self):
        chunks = self._chunks([_item(1, 2, donator=7), _item(2, 3, donator=8), _item(3, 2)])
        assert sorted(sum(e["quantity"] for e in c) for c in chunks) == [1, 1, 2, 3]

    def test_donor_switch_wins_over_item_switch(self):
        chunks = self._chunks([_item(1, 2, donator=DONATOR, single=True), _item(2, 3, donator=DONATOR)])
        assert [sum(e["quantity"] for e in c) for c in chunks] == [5]

    def test_stale_block_assignments_are_ignored(self):
        item = _item(1, 4, donator=DONATOR, assignments=[{"block_id": 9, "quantity": 2}])
        chunks = self._chunks([item], [{"id": 1, "block_id": 9, "item_id": 1, "quantity": 2}])
        assert [sum(e["quantity"] for e in c) for c in chunks] == [4]


class TestDraw:
    """End-to-end algorithm properties."""

    @pytest.mark.parametrize("seed", range(25))
    def test_all_units_on_one_common_day(self, seed):
        items = [
            _item(1, 6, (5, 12), DONATOR),
            _item(2, 3, (9, 24), DONATOR, single=True),
            _item(3, 2, (1, 11), DONATOR, assignments=[{"block_id": 1, "quantity": 2}]),
            _item(4, 2, assignments=[{"block_id": 1, "quantity": 2}]),
            *[_item(i, 1) for i in range(10, 40)],
        ]
        drawn = _draw(seed, items, [{"id": 1, "start_day": 1, "end_day": 4}])
        mine = [a for a in drawn if a["item_id"] in (1, 2, 3)]
        assert Counter(a["item_id"] for a in mine) == {1: 6, 2: 3, 3: 2}
        assert len({a["day"] for a in mine}) == 1
        assert 9 <= mine[0]["day"] <= 11
        # The implicit block never leaks a block_id (FK to the blocks table).
        assert all(a["block_id"] is None for a in mine)
        # The other item keeps its real block.
        block = [a for a in drawn if a["item_id"] == 4]
        assert {a["block_id"] for a in block} == {1}
        assert all(1 <= a["day"] <= 4 for a in block)
        assert len(drawn) == 6 + 3 + 2 + 2 + 30

    def test_day_varies_between_draws(self):
        items = [_item(1, 2, (5, 9), DONATOR), _item(2, 2, (5, 9), DONATOR)]
        assert {_draw(seed, items)[0]["day"] for seed in range(60)} == {5, 6, 7, 8, 9}

    @pytest.mark.parametrize("seed", range(25))
    def test_winner_limit_holds_inside_the_donor_chunk(self, seed):
        items = [_item(1, 20, donator=DONATOR), _item(2, 15, donator=DONATOR), _item(3, 5)]
        drawn = _draw(seed, items, doubles=4, triples=2, highest=36)
        wins = Counter(a["winning_number"] for a in drawn)
        assert 0 not in wins
        assert max(wins.values()) <= 3
        assert sum(1 for n in wins.values() if n == 3) <= 2
        assert sum(1 for n in wins.values() if n == 2) <= 4

    @pytest.mark.parametrize("seed", range(10))
    def test_very_large_donor_is_not_split_and_not_an_error(self, seed):
        """There is no per-day limit: a large donor fills one day, as for real blocks."""
        items = [_item(1, 200, donator=DONATOR), _item(2, 100, donator=DONATOR)]
        items += [_item(i, 1) for i in range(10, 33)]
        drawn = _draw(seed, items)
        assert len({a["day"] for a in drawn if a["item_id"] in (1, 2)}) == 1
        assert len(drawn) == 323
        assert all(1 <= a["day"] <= 24 for a in drawn)


class TestConflictCheck:
    """raise_if_donator_days_conflict stops a draw that has no admissible day."""

    def test_disjoint_ranges_raise(self):
        items = [_item(1, 1, (1, 5), DONATOR), _item(2, 1, (6, 9), DONATOR)]
        with pytest.raises(ValidationError) as error:
            raise_if_donator_days_conflict(items)
        assert error.value.error_code == "draw.donator_no_common_day"
        assert str(DONATOR) in str(error.value)

    def test_names_all_donors_in_fields_only(self):
        """The message is logged, so it carries ids, not names."""
        items = [
            {**_item(1, 1, (1, 5), 7), "donator_name": "Bakery"},
            {**_item(2, 1, (6, 9), 7), "donator_name": "Bakery"},
            {**_item(3, 1, (1, 5), 8), "donator_name": "Florist"},
            {**_item(4, 1, (6, 9), 8), "donator_name": "Florist"},
            {**_item(5, 1, (6, 9), 9), "donator_name": "Fine"},
        ]
        with pytest.raises(ValidationError) as error:
            raise_if_donator_days_conflict(items)
        assert error.value.fields == {"donators": "Bakery, Florist"}
        assert "Bakery" not in str(error.value)

    def test_one_shared_day_is_enough_and_donors_are_independent(self):
        raise_if_donator_days_conflict(
            [
                _item(1, 1, (1, 5), 7),
                _item(2, 1, (5, 9), 7),
                _item(3, 1, (20, 24), 8),
                _item(4, 1, (1, 2)),
                _item(5, 1, (10, 11)),
            ]
        )
