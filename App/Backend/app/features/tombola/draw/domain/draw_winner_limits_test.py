"""Tests for the winner limits of the draw (#217).

Randomness is seeded through ``DrawAlgorithm(seed=...)``; the tests assert
properties over many seeds, never one exact result.
"""

from collections import Counter
from itertools import combinations_with_replacement, product

import pytest

from app.features.tombola.draw.domain.draw_algorithm import DrawAlgorithm

NO_WINNER = 0


def _draw(units, highest, doubles, triples, seed=0, rng=None):
    """Draw single units; return the wins per number and the units without a winner."""
    items = [{"id": 1, "quantity": units, "min_day": 1, "max_day": 24, "block_assignments": []}]
    result = DrawAlgorithm(seed=seed, rng=rng).execute_draw(items, [], doubles, triples, highest)
    assert len(result["assignments"]) == units
    wins = Counter(a["winning_number"] for a in result["assignments"])
    return wins, wins.pop(NO_WINNER, 0)


def _assert_within_limits(wins, highest, doubles, triples):
    per_count = Counter(wins.values())
    assert all(1 <= number <= highest for number in wins)
    assert set(per_count) <= {1, 2, 3}
    assert per_count[2] <= doubles
    assert per_count[3] <= triples


def _solvable_unit_counts(highest, doubles, triples):
    """Try every distribution of 0 to 3 wins over all numbers (independent of the code)."""
    return {
        sum(wins)
        for wins in combinations_with_replacement(range(4), highest)
        if wins.count(2) <= doubles and wins.count(3) <= triples
    }


@pytest.mark.parametrize(
    ("highest", "doubles", "triples"), list(product(range(6), range(4), range(4)))
)
def test_as_many_units_as_the_limits_permit_get_a_winner(highest, doubles, triples):
    solvable = _solvable_unit_counts(highest, doubles, triples)
    for units, seed in product(range(1, 3 * highest + 3), range(3)):
        wins, without_winner = _draw(units, highest, doubles, triples, seed)
        _assert_within_limits(wins, highest, doubles, triples)
        assert units - without_winner == max(n for n in solvable if n <= units)


@pytest.mark.parametrize("seed", range(50))
def test_reported_case_leaves_one_unit_without_a_winner(seed):
    """20 numbers, no doubles, one triple: 22 of the 23 units get a number."""
    wins, without_winner = _draw(23, highest=20, doubles=0, triples=1, seed=seed)
    _assert_within_limits(wins, 20, 0, 1)
    assert (sum(wins.values()), without_winner) == (22, 1)


@pytest.mark.parametrize(("units", "triples"), [(21, 1), (22, 1), (23, 2)])
def test_triples_are_reachable_without_any_double(units, triples):
    """A third win needs a second one on the way, which the double limit must not block."""
    drawn_triples = set()
    for seed in range(30):
        wins, without_winner = _draw(units, highest=20, doubles=0, triples=triples, seed=seed)
        _assert_within_limits(wins, 20, 0, triples)
        assert without_winner == 0
        drawn_triples.update(number for number, count in wins.items() if count == 3)
    assert len(drawn_triples) > 5, "the triple winners must be random"


def test_triple_winners_are_spread_evenly_without_any_double():
    """Neither a part of the numbers nor the early or late units may be favoured."""
    highest, units, seeds = 20, 23, 600
    item = {"id": 1, "quantity": units, "min_day": 1, "max_day": 24, "block_assignments": []}
    by_quarter, by_third = Counter(), Counter()
    for seed in range(seeds):
        drawn = DrawAlgorithm(seed=seed).execute_draw([item], [], 0, 2, highest)["assignments"]
        numbers = [a["winning_number"] for a in drawn]
        triples = {n for n, count in Counter(numbers).items() if count == 3}
        by_quarter.update((n - 1) * 4 // highest for n in triples)
        by_third.update(i * 3 // units for i, n in enumerate(numbers) if n in triples)

    winners, wins = 2 * seeds, 6 * seeds
    for quarter in range(4):
        assert by_quarter[quarter] / winners == pytest.approx(1 / 4, abs=0.05)
    for third in range(3):
        assert by_third[third] / wins == pytest.approx(1 / 3, abs=0.05)


class _StuckRng:
    """Always picks the first entry, so retrying never finds another number."""

    def choice(self, seq):
        return seq[0]

    def randrange(self, _stop):
        return 0


@pytest.mark.parametrize(("units", "doubles"), [(3, 0), (6, 1)])
def test_unlucky_retries_still_end_in_a_permitted_number(units, doubles):
    """Few permitted numbers among many: running out of retries must not break a limit."""
    highest = 3 + doubles
    wins, without_winner = _draw(units, highest, doubles, triples=1, rng=_StuckRng())
    _assert_within_limits(wins, highest, doubles, 1)
    assert without_winner == 0
