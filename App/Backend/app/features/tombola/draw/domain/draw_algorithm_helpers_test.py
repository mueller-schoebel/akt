"""Tests for DrawAlgorithmHelpers."""

from app.features.tombola.draw.domain.draw_algorithm_helpers import (
    DrawAlgorithmHelpers,
)


class TestCreateDayList:
    """Tests für DrawAlgorithmHelpers.create_day_list."""

    def test_single_day_range_does_not_raise(self):
        """Ein Item/Block mit raffle_start_day == raffle_end_day (ein einzelner
        Tag, laut Datenmodell explizit erlaubt) darf nicht zu
        `ValueError: empty range for randrange()` führen.
        """
        chunks = [
            [
                {
                    "item_id": 1,
                    "quantity": 2,
                    "raffle_start_day": 24,
                    "raffle_end_day": 24,
                }
            ]
        ]

        day_list = DrawAlgorithmHelpers.create_day_list([], chunks)

        assert day_list[23] == [24, 2]
        assert sum(capacity for _, capacity in day_list) == 2

    def test_multi_day_range_assigns_within_bounds(self):
        """Ein Item mit einer Mehr-Tages-Range darf nur innerhalb dieser Range landen."""
        chunks = [
            [
                {
                    "item_id": 1,
                    "quantity": 3,
                    "raffle_start_day": 5,
                    "raffle_end_day": 7,
                }
            ]
        ]

        day_list = DrawAlgorithmHelpers.create_day_list([], chunks)

        assigned_days = [day for day, capacity in day_list if capacity > 0]
        assert assigned_days
        assert all(5 <= day <= 7 for day in assigned_days)
        assert sum(capacity for _, capacity in day_list) == 3

    def test_covers_every_day_when_chunks_at_least_match_days(self):
        """Anforderung: Bei >= 24 Chunks über volle Range muss jeder Tag mindestens
        einmal abgedeckt werden ("Each day gets min. 1, max. N prizes").
        """
        chunks = [
            [{"item_id": i, "quantity": 1, "raffle_start_day": 1, "raffle_end_day": 24}]
            for i in range(24)
        ]

        day_list = DrawAlgorithmHelpers.create_day_list([], chunks)

        assert all(capacity >= 1 for _, capacity in day_list)

    def test_distributes_surplus_chunks_evenly(self):
        """Anforderung: Mit 48 Chunks über volle Range bekommt jeder Tag genau 2."""
        chunks = [
            [{"item_id": i, "quantity": 1, "raffle_start_day": 1, "raffle_end_day": 24}]
            for i in range(48)
        ]

        day_list = DrawAlgorithmHelpers.create_day_list([], chunks)

        assert all(capacity == 2 for _, capacity in day_list)
