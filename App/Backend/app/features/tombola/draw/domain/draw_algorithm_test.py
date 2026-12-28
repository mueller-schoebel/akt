"""
Property-Based Tests für DrawAlgorithm.

Diese Tests prüfen die Anforderungen des Algorithmus, nicht die Implementierung.
Der Algorithmus nutzt secrets module für kryptographische Randomness (non-deterministic).
Für Tests verwenden wir mock.patch um die randomness zu kontrollieren.

Anforderungen:
1. Date Range Constraints: Items nur innerhalb min_day/max_day
2. Block Constraints: Block-Items am gleichen Tag
3. Double/Triple Winner Limits: Gewinnnummern max 2x/3x
4. Vollständigkeit: Alle Items werden verlost
5. Gültigkeit: Alle Tage zwischen 1-24
"""

from collections import Counter

from app.features.tombola.draw.domain.draw_algorithm import DrawAlgorithm


class TestDrawAlgorithmProperties:
    """Property-based tests für DrawAlgorithm."""

    def test_all_items_are_drawn(self):
        """
        Anforderung: ALLE Items müssen verlost werden.

        Property: Anzahl Assignments == Summe aller Item-Quantities
        """
        algo = DrawAlgorithm(seed=42)

        items = [
            {
                "id": 1,
                "quantity": 3,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [],
            },
            {
                "id": 2,
                "quantity": 5,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [],
            },
            {
                "id": 3,
                "quantity": 2,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [],
            },
        ]

        total_quantity = sum(item["quantity"] for item in items)

        result = algo.execute_draw(items, [], 5, 3, 1000)

        assert (
            len(result["assignments"]) == total_quantity
        ), f"Erwartet {total_quantity} Assignments, bekommen {len(result['assignments'])}"

    def test_date_range_constraints_are_respected(self):
        """
        Anforderung: Items dürfen nur innerhalb ihrer Date-Range verlost werden.

        Property: Für jedes Item mit min_day/max_day: day >= min_day AND day <= max_day
        """
        algo = DrawAlgorithm(seed=42)

        items = [
            {
                "id": 1,
                "quantity": 5,
                "min_day": 5,
                "max_day": 10,
                "block_assignments": [],
            },
            {
                "id": 2,
                "quantity": 3,
                "min_day": 15,
                "max_day": 20,
                "block_assignments": [],
            },
            {
                "id": 3,
                "quantity": 2,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [],
            },
        ]

        result = algo.execute_draw(items, [], 5, 3, 1000)

        # Prüfe jedes Assignment
        for assignment in result["assignments"]:
            item_id = assignment["item_id"]
            day = assignment["day"]

            # Finde zugehöriges Item
            item = next(i for i in items if i["id"] == item_id)

            assert (
                item["min_day"] <= day <= item["max_day"]
            ), f"Item {item_id} an Tag {day}, erlaubt: {item['min_day']}-{item['max_day']}"

    def test_all_days_are_within_valid_range(self):
        """
        Anforderung: Alle Auslosungen müssen an gültigen Tagen (1-24) stattfinden.

        Property: Für jedes Assignment: 1 <= day <= 24
        """
        algo = DrawAlgorithm(seed=42)

        items = [
            {
                "id": 1,
                "quantity": 10,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [],
            },
        ]

        result = algo.execute_draw(items, [], 5, 3, 1000)

        for assignment in result["assignments"]:
            day = assignment["day"]
            assert 1 <= day <= 24, f"Ungültiger Tag: {day}"

    def test_every_day_gets_at_least_one_prize_when_items_cover_all_days(self):
        """
        Anforderung: "Each day (1-24) gets min. 1, max. N prizes" (Docs/documentation/
        specs/requirements/draw-algorithm.md). Bei genügend Items über die volle
        Range darf kein Tag leer bleiben.

        Property: Bei 24 Items (min_day=1, max_day=24) werden alle 24 Tage getroffen.
        Geprüft über mehrere Seeds, weil der Bug rein statistischer Natur war.
        """
        items = [
            {
                "id": i,
                "quantity": 1,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [],
            }
            for i in range(24)
        ]

        for seed in range(20):
            algo = DrawAlgorithm(seed=seed)
            result = algo.execute_draw(items, [], 5, 3, 1000)
            days_hit = {a["day"] for a in result["assignments"]}
            assert days_hit == set(range(1, 25)), (
                f"Seed {seed}: Tag(e) ohne Preis: {set(range(1, 25)) - days_hit}"
            )

    def test_block_items_are_drawn_on_same_day(self):
        """
        Anforderung: Items die einem Block zugeordnet sind, MÜSSEN am gleichen Tag verlost werden.

        Property: Alle Assignments mit gleichem block_id haben gleichen day
        """
        algo = DrawAlgorithm(seed=42)

        items = [
            {
                "id": 1,
                "quantity": 3,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [{"block_id": 1, "quantity": 2}],
            },
            {
                "id": 2,
                "quantity": 2,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [{"block_id": 1, "quantity": 2}],
            },
        ]

        result = algo.execute_draw(items, [], 5, 3, 1000)

        # Finde alle Assignments mit block_id=1
        block_assignments = [a for a in result["assignments"] if a.get("block_id") == 1]

        if len(block_assignments) > 0:
            # Alle müssen am gleichen Tag sein
            days = {a["day"] for a in block_assignments}
            assert len(days) == 1, f"Block-Items an verschiedenen Tagen: {days}"

    def test_double_winner_limit_is_respected(self):
        """
        Anforderung: Maximal max_double_winners Nummern dürfen 2x gewinnen.

        Property: Anzahl Nummern mit 2 Gewinnen <= max_double_winners
        """
        algo = DrawAlgorithm(seed=42)

        max_double_winners = 3
        max_triple_winners = 1

        items = [
            {
                "id": 1,
                "quantity": 15,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [],
            },
        ]

        result = algo.execute_draw(
            items, [], max_double_winners, max_triple_winners, 50
        )

        # Zähle Gewinne pro Nummer
        winning_numbers = [a["winning_number"] for a in result["assignments"]]
        win_counts = Counter(winning_numbers)

        double_winners = sum(1 for count in win_counts.values() if count == 2)

        assert (
            double_winners <= max_double_winners
        ), f"Zu viele Zweifachgewinner: {double_winners} > {max_double_winners}"

    def test_triple_winner_limit_is_respected(self):
        """
        Anforderung: Maximal max_triple_winners Nummern dürfen 3x gewinnen.

        Property: Anzahl Nummern mit 3 Gewinnen <= max_triple_winners
        """
        algo = DrawAlgorithm(seed=42)

        max_double_winners = 5
        max_triple_winners = 2

        items = [
            {
                "id": 1,
                "quantity": 20,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [],
            },
        ]

        result = algo.execute_draw(
            items, [], max_double_winners, max_triple_winners, 50
        )

        # Zähle Gewinne pro Nummer
        winning_numbers = [a["winning_number"] for a in result["assignments"]]
        win_counts = Counter(winning_numbers)

        triple_winners = sum(1 for count in win_counts.values() if count >= 3)

        assert (
            triple_winners <= max_triple_winners
        ), f"Zu viele Dreifachgewinner: {triple_winners} > {max_triple_winners}"

    def test_no_winner_exceeds_three_wins(self):
        """
        Anforderung: KEINE Gewinnnummer darf mehr als 3x gewinnen.

        Property: Für alle Nummern: win_count <= 3
        """
        algo = DrawAlgorithm(seed=42)

        items = [
            {
                "id": 1,
                "quantity": 25,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [],
            },
        ]

        result = algo.execute_draw(items, [], 10, 5, 50)

        # Zähle Gewinne pro Nummer
        winning_numbers = [a["winning_number"] for a in result["assignments"]]
        win_counts = Counter(winning_numbers)

        max_wins = max(win_counts.values()) if win_counts else 0

        assert max_wins <= 3, f"Gewinnnummer hat mehr als 3x gewonnen: {max_wins}"

    def test_empty_items_returns_empty_assignments(self):
        """
        Anforderung: Bei leerer Items-Liste soll leere Assignments-Liste zurückkommen.

        Edge Case: Keine Items zum Verlosen
        """
        algo = DrawAlgorithm(seed=42)

        result = algo.execute_draw([], [], 5, 3, 1000)

        assert result["assignments"] == []

    def test_algorithm_is_deterministic_with_seed(self):
        """
        Anforderung: Mit gesetztem Seed muss der Algorithmus gleiche Ergebnisse liefern.

        Property: execute_draw mit same seed == identische results
        """
        items = [
            {
                "id": 1,
                "quantity": 5,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [],
            },
            {
                "id": 2,
                "quantity": 3,
                "min_day": 5,
                "max_day": 15,
                "block_assignments": [],
            },
        ]

        algo1 = DrawAlgorithm(seed=42)
        result1 = algo1.execute_draw(items.copy(), [], 5, 3, 100)

        algo2 = DrawAlgorithm(seed=42)
        result2 = algo2.execute_draw(items.copy(), [], 5, 3, 100)

        # Ergebnisse müssen identisch sein
        assert len(result1["assignments"]) == len(result2["assignments"])

        for a1, a2 in zip(result1["assignments"], result2["assignments"], strict=False):
            assert a1["item_id"] == a2["item_id"]
            assert a1["day"] == a2["day"]
            assert a1["winning_number"] == a2["winning_number"]

    def test_complex_scenario_with_all_constraints(self):
        """
        Anforderung: Komplexes Szenario mit allen Constraints zusammen.

        Testfall:
        - Items mit unterschiedlichen Date-Ranges
        - Block-Items
        - Double/Triple Winner Limits
        - Alle Properties müssen erfüllt sein
        """
        algo = DrawAlgorithm(seed=42)

        items = [
            # Block-Items
            {
                "id": 1,
                "quantity": 3,
                "min_day": 5,
                "max_day": 15,
                "block_assignments": [{"block_id": 1, "quantity": 2}],
            },
            {
                "id": 2,
                "quantity": 2,
                "min_day": 10,
                "max_day": 20,
                "block_assignments": [{"block_id": 1, "quantity": 2}],
            },
            # Normale Items mit Date-Ranges
            {
                "id": 3,
                "quantity": 5,
                "min_day": 1,
                "max_day": 10,
                "block_assignments": [],
            },
            {
                "id": 4,
                "quantity": 4,
                "min_day": 15,
                "max_day": 24,
                "block_assignments": [],
            },
            # Normale Items ohne Constraints
            {
                "id": 5,
                "quantity": 3,
                "min_day": 1,
                "max_day": 24,
                "block_assignments": [],
            },
        ]

        max_double_winners = 3
        max_triple_winners = 1

        result = algo.execute_draw(
            items, [], max_double_winners, max_triple_winners, 100
        )

        # Property 1: Alle Items verlost
        total_quantity = sum(item["quantity"] for item in items)
        assert len(result["assignments"]) == total_quantity

        # Property 2: Date-Ranges respektiert
        for assignment in result["assignments"]:
            item_id = assignment["item_id"]
            day = assignment["day"]
            item = next(i for i in items if i["id"] == item_id)
            assert item["min_day"] <= day <= item["max_day"]

        # Property 3: Block-Items am gleichen Tag
        block_assignments = [a for a in result["assignments"] if a.get("block_id") == 1]
        if block_assignments:
            block_days = {a["day"] for a in block_assignments}
            assert len(block_days) == 1

        # Property 4: Winner Limits
        winning_numbers = [a["winning_number"] for a in result["assignments"]]
        win_counts = Counter(winning_numbers)

        double_winners = sum(1 for count in win_counts.values() if count == 2)
        triple_winners = sum(1 for count in win_counts.values() if count >= 3)
        max_wins = max(win_counts.values()) if win_counts else 0

        assert double_winners <= max_double_winners
        assert triple_winners <= max_triple_winners
        assert max_wins <= 3
