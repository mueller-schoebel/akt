"""Winning numbers for the draw, within the limits for double and triple winners (#217).

The limits apply to the finished draw: at most ``doubles`` numbers win exactly
twice, at most ``triples`` win exactly three times, and none wins more often.
"""

from typing import Any

from app.core.shared.exceptions import ValidationError

MAX_RANDOM_ATTEMPTS = 10000


def fewest_triples(units: int, highest: int, doubles: int, triples: int) -> int | None:
    """Return the fewest triple winners with which ``units`` prizes can be drawn.

    With ``t`` triple winners, ``highest - t`` numbers are left for the other
    prizes. Whatever exceeds them needs double winners.

    Returns:
        The number of triple winners, or ``None`` if no permitted assignment exists.
    """
    for count in range(min(triples, highest, units // 3) + 1):
        free_numbers = highest - count
        needed_doubles = max(0, units - 3 * count - free_numbers)
        if needed_doubles <= min(doubles, free_numbers):
            return count
    return None


class WinningNumberPool:
    """Hands out one random winning number per prize unit without breaking a limit."""

    def __init__(self, units: int, highest: int, doubles: int, triples: int, rng: Any):
        """Prepare the numbers 1 to ``highest`` for exactly ``units`` picks.

        Raises:
            ValidationError: ``draw.winner_limits_too_low`` if no permitted
                assignment exists. Nothing has been drawn by then.
        """
        triple_count = fewest_triples(units, highest, doubles, triples)
        if triple_count is None:
            raise ValidationError(
                f"{units} prize units cannot be assigned to {highest} winning numbers with "
                f"at most {doubles} double and {triples} triple winners.",
                error_code="draw.winner_limits_too_low",
            )
        self._rng = rng
        self._doubles = doubles
        self._triples = triples
        self._actual_doubles = 0
        self._actual_triples = 0
        self._entries = [[number, 0] for number in range(1, highest + 1)]
        # Picking one by one turns a double winner into a triple winner. Without
        # any permitted double that never happens, so these wins are fixed upfront.
        self._prepared = (
            self._shuffled_wins(units, highest, triple_count)
            if doubles == 0 and units > highest
            else []
        )

    def _shuffled_wins(self, units: int, highest: int, triple_count: int) -> list[int]:
        """Choose random triple and single winners and return their wins in random order."""
        single_count = units - 3 * triple_count
        winners = self._rng.sample(range(1, highest + 1), triple_count + single_count)
        wins: list[int] = winners[:triple_count] * 3 + winners[triple_count:]
        self._rng.shuffle(wins)
        return wins

    def pick(self) -> int:
        """Return the winning number for the next prize unit."""
        if self._prepared:
            return self._prepared.pop()

        for _ in range(MAX_RANDOM_ATTEMPTS):
            entry = self._rng.choice(self._entries)
            if self._is_permitted(entry):
                return self._win(entry)
            if self._is_exhausted(entry):
                self._entries.remove(entry)
        # Only few of many numbers are still permitted: choose among those directly.
        # There always is one, because __init__ has checked that a solution exists.
        return self._win(self._rng.choice([e for e in self._entries if self._is_permitted(e)]))

    def _is_permitted(self, entry: list[int]) -> bool:
        """Return whether one more win for this number keeps the limits."""
        wins = entry[1]
        return (
            wins == 0
            or (wins == 1 and self._actual_doubles < self._doubles)
            or (wins == 2 and self._actual_triples < self._triples)
        )

    def _is_exhausted(self, entry: list[int]) -> bool:
        """Return whether this refused number can never win again.

        A number with one win may get another chance: a new triple winner frees
        a place among the double winners.
        """
        return entry[1] != 1 or self._actual_triples >= self._triples

    def _win(self, entry: list[int]) -> int:
        """Count one more win for this number."""
        entry[1] += 1
        if entry[1] == 2:
            self._actual_doubles += 1
        elif entry[1] == 3:
            self._actual_doubles -= 1
            self._actual_triples += 1
            self._entries.remove(entry)
        return entry[0]
