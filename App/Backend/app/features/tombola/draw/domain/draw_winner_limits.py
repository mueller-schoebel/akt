"""Winning numbers for the draw, within the limits for double and triple winners (#217).

The limits apply to the finished draw: at most ``doubles`` numbers win exactly
twice, at most ``triples`` win exactly three times, and none wins more often.
"""

from typing import Any

MAX_RANDOM_ATTEMPTS = 10000
NO_WINNER = 0


class WinningNumberPool:
    """Hands out one random winning number per prize unit without breaking a limit.

    As many units as the limits permit get a number. Only the units after that
    are left without a winner.
    """

    def __init__(self, units: int, highest: int, doubles: int, triples: int, rng: Any):
        """Prepare the numbers 1 to ``highest`` for ``units`` picks."""
        self._rng = rng
        self._doubles = doubles
        self._triples = triples
        self._actual_doubles = 0
        self._actual_triples = 0
        self._entries = [[number, 0] for number in range(1, highest + 1)]
        # Picking one by one turns a double winner into a triple winner. Without
        # any permitted double that never happens, so these wins are fixed upfront.
        self._prepared: list[int] = []
        if doubles == 0 and triples > 0 and units > highest:
            self._prepared = self._shuffled_wins(units, highest)
            self._entries = []

    def _shuffled_wins(self, units: int, highest: int) -> list[int]:
        """Choose random triple and single winners and return their wins in random order.

        Serves as many units as possible, with as few triple winners as possible.
        """
        max_triples = min(self._triples, highest, units // 3)
        # max() returns the first, i.e. smallest, of several equally good counts.
        triple_count = max(range(max_triples + 1), key=lambda count: min(units, highest + 2 * count))
        single_count = min(units, highest + 2 * triple_count) - 3 * triple_count
        winners = self._rng.sample(range(1, highest + 1), triple_count + single_count)
        wins: list[int] = winners[:triple_count] * 3 + winners[triple_count:]
        self._rng.shuffle(wins)
        return wins

    def pick(self) -> int:
        """Return the next unit's winning number, or ``NO_WINNER`` if none is permitted."""
        if self._prepared:
            return self._prepared.pop()

        for _ in range(MAX_RANDOM_ATTEMPTS):
            if not self._entries:
                return NO_WINNER
            entry = self._rng.choice(self._entries)
            if self._is_permitted(entry):
                return self._win(entry)
            if self._is_exhausted(entry):
                self._entries.remove(entry)
        # Only few of many numbers are still permitted: choose among those directly.
        permitted = [entry for entry in self._entries if self._is_permitted(entry)]
        return self._win(self._rng.choice(permitted)) if permitted else NO_WINNER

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
