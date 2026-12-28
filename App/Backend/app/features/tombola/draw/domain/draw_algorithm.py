"""Tombola draw algorithm - Human-designed algorithm.

Algorithmus-Logik:
1. Chunks: Gruppiere Items nach Blocks und Date-Ranges
2. Sortiere Chunks nach Schwierigkeit (enge Zeitfenster + hohe Quantität zuerst)
3. Day-Liste: Verteile verfügbare Kapazitäten auf 24 Tage
4. Für jeden Chunk: Wähle zufälligen Tag innerhalb Range und weise Gewinnnummern zu
"""

import random
from typing import Any

from app.features.tombola.draw.domain.draw_algorithm_helpers import DrawAlgorithmHelpers


class DrawAlgorithm:
    """Auslosungs-Algorithmus für Adventskalender-Tombola.

    Strategie:
    - Schwierige Chunks (enge Date-Ranges, hohe Quantität) zuerst
    - Blocks am selben Tag ziehen (je Einheit eine eigene Gewinnzahl)
    - Double/Triple Winner Limits beachten
    - Gleichmäßige Verteilung über 24 Tage.
    """

    def __init__(self, seed: int | None = None, rng: Any = None):
        """Initialize the draw algorithm."""
        self.seed = seed
        # nosec B311 reason (AT-250, review 2027-04-15): seeded Random is for
        # reproducible tests only; production uses SystemRandom.
        self.rng = rng or (
            random.Random(seed) if seed is not None else random.SystemRandom()  # nosec B311
        )

    def execute_draw(
        self,
        items: list[dict[str, Any]],
        blocks: list[dict[str, Any]],
        max_double_winners: int,
        max_triple_winners: int,
        highest_winnumber: int,
    ) -> dict[str, Any]:
        """Execute the draw algorithm."""
        if not items:
            return {"assignments": []}

        year_metadata = {
            "highest_ticket_number": highest_winnumber,
            "max_double_winners": max_double_winners,
            "max_triple_winners": max_triple_winners,
        }

        block_periods = {
            b["id"]: (b.get("start_day", 1), b.get("end_day", 24)) for b in blocks
        }
        block_assignments: list[dict[str, Any]] = []
        for item in items:
            for ba in item.get("block_assignments", []):
                b_id = ba["block_id"]
                if b_id in block_periods:
                    s_day, e_day = block_periods[b_id]
                    block_assignments.append(
                        {
                            "id": len(block_assignments) + 1,
                            "block_id": b_id,
                            "item_id": item["id"],
                            "quantity": ba["quantity"],
                            "start_day": s_day,
                            "end_day": e_day,
                        }
                    )
                else:
                    block_assignments.append(
                        {
                            "id": len(block_assignments) + 1,
                            "block_id": b_id,
                            "item_id": item["id"],
                            "quantity": ba["quantity"],
                        }
                    )
        algo_items = [
            {
                "id": item["id"],
                "quantity": item["quantity"],
                "raffle_start_day": item["min_day"],
                "raffle_end_day": item["max_day"],
                "raffle_as_single_block": item.get("raffle_as_single_block", False),
                "block_assignments": item.get("block_assignments", []),
            }
            for item in items
        ]

        draws = self._algo(algo_items, year_metadata, block_assignments)

        assignments = []
        for draw in draws:
            assignments.append(
                {
                    "item_id": draw["item_id"],
                    "day": draw["draw_day"],
                    "winning_number": draw["winning_number"],
                    "block_id": draw.get("block_id"),
                    "quantity": 1,
                }
            )

        return {"assignments": assignments}

    def _algo(self, items, year_metadata, block_assignments):
        """Haupt-Auslosungsalgorithmus."""
        highest_winnum = year_metadata["highest_ticket_number"]
        twos = year_metadata["max_double_winners"]
        threes = year_metadata["max_triple_winners"]
        winnum_list = self._create_winnum_list(highest_winnum)
        chunks = DrawAlgorithmHelpers.create_chunks(items, block_assignments)
        day_list = DrawAlgorithmHelpers.create_day_list(items, chunks, rng=self.rng)
        return self._create_draws(twos, threes, day_list, winnum_list, chunks)

    def _create_draws(self, twos, threes, day_list, winnum_list, chunks):
        """Erstellt die Auslosungen für alle Chunks."""
        draws = []
        actual_twos = 0
        actual_threes = 0

        for chunk in chunks:
            chunk_size = sum(item["quantity"] for item in chunk)

            available_days_indexes = DrawAlgorithmHelpers.get_available_days(
                chunk[0]["raffle_start_day"],
                chunk[0]["raffle_end_day"],
                day_list,
                chunk_size,
            )

            if len(available_days_indexes) > 0:
                random_day_index = self.rng.choice(available_days_indexes)
                selected_day = day_list[random_day_index][0]
                if day_list[random_day_index][1] > chunk_size:
                    day_list[random_day_index][1] -= chunk_size
                else:
                    day_list.pop(random_day_index)
            else:
                selected_day = (
                    self.rng.randrange(
                        chunk[0]["raffle_end_day"] - chunk[0]["raffle_start_day"] + 1
                    )
                    + chunk[0]["raffle_start_day"]
                )

            for item in chunk:
                for _ in range(item["quantity"]):
                    random_winnum_is_viable = False
                    attempts = 0
                    max_attempts = 10000

                    while not random_winnum_is_viable and attempts < max_attempts:
                        if not winnum_list:
                            random_winnum = [0, 0]
                            random_winnum_is_viable = True
                            break

                        random_winnum = self.rng.choice(winnum_list)

                        if random_winnum[1] == 0:
                            random_winnum[1] += 1
                            random_winnum_is_viable = True
                        elif random_winnum[1] == 1:
                            if actual_twos >= twos and actual_threes >= threes:
                                winnum_list.remove(random_winnum)
                            elif actual_twos < twos:
                                random_winnum[1] += 1
                                actual_twos += 1
                                random_winnum_is_viable = True
                        elif random_winnum[1] == 2:
                            if actual_threes >= threes:
                                winnum_list.remove(random_winnum)
                            else:
                                random_winnum[1] += 1
                                actual_threes += 1
                                actual_twos -= 1
                                winnum_list.remove(random_winnum)
                                random_winnum_is_viable = True
                        else:
                            winnum_list.remove(random_winnum)

                        attempts += 1

                    draw = {
                        "item_id": item["item_id"],
                        "draw_day": selected_day,
                        "winning_number": random_winnum[0],
                    }

                    if "block_id" in item and item["block_id"] is not None:
                        draw["block_id"] = item["block_id"]

                    draws.append(draw)

        return draws

    def _create_winnum_list(self, highest_winnum):
        """Create list of all winning numbers: [[1, 0], [2, 0], ..., [highest_winnum, 0]]."""
        return [[i, 0] for i in range(1, highest_winnum + 1)]
