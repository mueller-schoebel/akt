"""Tests for the winner limits of the draw (#217).

Randomness is seeded through ``DrawAlgorithm(seed=...)``; the tests assert
properties over many seeds, never one exact result.
"""

from collections import Counter
from itertools import combinations_with_replacement, product

import pytest

from app.core.shared.exceptions import ValidationError
from app.features.tombola.draw.domain.draw_algorithm import DrawAlgorithm

ERROR_CODE = "draw.winner_limits_too_low"


def _draw(units, highest, doubles, triples, seed=0, rng=None):
    """Draw single units and return the wins per number."""
    items = [{"id": 1, "quantity": units, "min_day": 1, "max_day": 24, "block_assignments": []}]
    result = DrawAlgorithm(seed=seed, rng=rng).execute_draw(items, [], doubles, triples, highest)
    return Counter(a["winning_number"] for a in result["assignments"])


def _assert_valid(wins, units, highest, doubles, triples):
    per_count = Counter(wins.values())
    assert sum(wins.values()) == units
    assert all(1 <= number <= highest for number in wins)
    assert max(wins.values()) <= 3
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
def test_draw_fails_exactly_when_no_permitted_assignment_exists(highest, doubles, triples):
    solvable = _solvable_unit_counts(highest, doubles, triples)
    for units, seed in product(range(1, 3 * highest + 3), range(3)):
        if units in solvable:
            wins = _draw(units, highest, doubles, triples, seed)
            _assert_valid(wins, units, highest, doubles, triples)
        else:
            with pytest.raises(ValidationError) as error:
                _draw(units, highest, doubles, triples, seed)
            assert error.value.error_code == ERROR_CODE


@pytest.mark.parametrize("seed", range(50))
def test_reported_case_fails_instead_of_exceeding_the_limit(seed):
    """20 numbers, no doubles, one triple: 22 units at most, 23 are impossible."""
    with pytest.raises(ValidationError) as error:
        _draw(23, highest=20, doubles=0, triples=1, seed=seed)
    assert error.value.error_code == ERROR_CODE


@pytest.mark.parametrize(("units", "triples"), [(21, 1), (22, 1), (23, 2)])
def test_triples_are_reachable_without_any_double(units, triples):
    """A third win needs a second one on the way, which the double limit must not block."""
    drawn_triples = set()
    for seed in range(30):
        wins = _draw(units, highest=20, doubles=0, triples=triples, seed=seed)
        _assert_valid(wins, units, 20, 0, triples)
        drawn_triples.update(number for number, count in wins.items() if count == 3)
    assert len(drawn_triples) > 5, "the triple winners must be random"


class _StuckRng:
    """Always picks the first entry, so retrying never finds another number."""

    def choice(self, seq):
        return seq[0]

    def randrange(self, _stop):
        return 0


@pytest.mark.parametrize(("units", "doubles"), [(3, 0), (6, 1)])
def test_unlucky_retries_still_end_in_a_permitted_number(units, doubles):
    """Few permitted numbers among many: running out of retries must not break a limit."""
    wins = _draw(units, highest=3 + doubles, doubles=doubles, triples=1, rng=_StuckRng())
    _assert_valid(wins, units, 3 + doubles, doubles, 1)
