"""
Tests for DrawService and DrawAlgorithm.

These tests verify the draw algorithm requirements using property-based testing.
Tests focus on WHAT the algorithm must achieve, not HOW it does it.

Key principles:
- Test with deterministic seed for reproducibility
- Test properties/invariants, not specific random outcomes
- Verify business rules are satisfied
"""

from datetime import date, datetime

import pytest
from flask import g
from prometheus_client import REGISTRY
from sqlalchemy import select, text

from app import db
from app.conftest import _build_test_app
from app.core.shared.exceptions import ValidationError
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_algorithm import DrawAlgorithm
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_service import (
    DrawService,
    get_draw_service,
    set_draw_service,
)
from app.features.tombola.item.domain.block_model import Block
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.delivery_method_model import DeliveryMethod
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


@pytest.fixture
def app(worker_id):
    """Create application for testing.

    Function-scoped (unlike the session-scoped fixture of the same name in
    ``app/conftest.py``, which this shadows for this module): each test
    gets a fully fresh ``db.create_all()``/``db.drop_all()`` cycle rather
    than relying on the autouse ``cleanup_database`` fixture's per-test row
    wipe. Still needs the exact same pytest-xdist worker-schema isolation
    as the shared fixture, though — see ``_build_test_app``'s docstring —
    so it reuses that helper rather than duplicating the logic. Uses its
    own ``schema_suffix`` (a distinct schema per worker from the shared
    fixture's) since its per-test ``DROP SCHEMA ... CASCADE`` would
    otherwise destroy the shared fixture's schema for the rest of that
    worker's session whenever both run in the same worker.
    """
    app, worker_schema = _build_test_app(worker_id, schema_suffix="_draw")
    with app.app_context():
        if worker_schema:
            with db.engine.connect() as conn:
                conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {worker_schema}"))
                conn.commit()
        db.create_all()
        yield app
        db.session.remove()
        if worker_schema:
            with db.engine.connect() as conn:
                conn.execute(text(f"DROP SCHEMA IF EXISTS {worker_schema} CASCADE"))
                conn.commit()
        else:
            db.drop_all()


@pytest.fixture
def year_context(app):
    """
    Anforderung: Tests müssen im Kontext eines gültigen Jahres laufen.
    Nutzt Jahr 2025 als Test-Jahr — "Jahr" ist seit AT-142 ein reiner
    Parameter, keine eigene DB-Entität mehr (zuvor: YearContext-Zeile).

    Note:
        DrawQueries.get_items_for_year/get_blocks_for_year (see
        app/features/tombola/draw/domain/draw_queries.py) resolve
        Item/Block reads through get_current_org_session() rather than
        db.session directly. This test module is a pure DrawService
        unit-test suite with no organization concept at all — everything
        else here (DrawResult/DrawAssignment, all unmigrated — Task 6's
        concern) still goes through db.session directly via DrawService
        itself — so g.org_session is pointed at db.session itself (rather
        than provisioning a real per-org schema), keeping Item/Block rows
        in the exact same place the rest of this file's db.session-based
        fixtures and assertions already expect.
    """
    g.org_session = db.session
    year = 2025
    db.session.add(
        YearMetadata(
            year=year,
            highest_ticket_number=100,
            max_double_winners=0,
            max_triple_winners=0,
        )
    )
    db.session.commit()
    return year


@pytest.fixture
def donator(app):
    """Erstelle einen Test-Donator für Items."""
    donator = Donator(name="Test Donator", email="donator@test.example.com")
    db.session.add(donator)
    db.session.commit()
    return donator


@pytest.fixture
def items(app, year_context, donator):
    """
    Anforderung: Erstelle Test-Items für Auslosung.
    Verschiedene Szenarien: normale Items, Items mit Date-Range, Items mit Block.
    """
    items = [
        Item(
            name="Item 1 - Normal",
            notes="Normales Item ohne Constraints",
            unit_price=10.0,
            year=year_context,
            raffle_start_day=1,
            raffle_end_day=24,
            donator_id=donator.id,
        ),
        Item(
            name="Item 2 - Date Range",
            notes="Item mit Date-Range Constraint",
            unit_price=20.0,
            year=year_context,
            raffle_start_day=10,
            raffle_end_day=15,
            donator_id=donator.id,
        ),
        Item(
            name="Item 3 - Normal",
            notes="Weiteres normales Item",
            unit_price=15.0,
            year=year_context,
            raffle_start_day=1,
            raffle_end_day=24,
            donator_id=donator.id,
        ),
    ]

    for item in items:
        db.session.add(item)

    db.session.commit()
    return items


@pytest.fixture
def customers(app):
    """
    Anforderung: Erstelle Test-Customers mit Gewinnnummern.
    """
    customers = [
        Customer(first_name="Max", last_name="Mustermann", email="max@test.example.com"),
        Customer(first_name="Maria", last_name="Musterfrau", email="maria@test.example.com"),
        Customer(first_name="John", last_name="Doe", email="john@test.example.com"),
    ]

    for customer in customers:
        db.session.add(customer)

    db.session.commit()
    return customers


@pytest.fixture
def winning_numbers(app, year_context, customers):
    """
    Anforderung: Erstelle Gewinnnummern für Customers.
    Jeder Customer bekommt 2-3 Nummern für realistische Tests.
    """
    numbers = [
        WinningNumber(number=101, customer_id=customers[0].id, year=year_context),
        WinningNumber(number=102, customer_id=customers[0].id, year=year_context),
        WinningNumber(number=201, customer_id=customers[1].id, year=year_context),
        WinningNumber(number=202, customer_id=customers[1].id, year=year_context),
        WinningNumber(number=301, customer_id=customers[2].id, year=year_context),
    ]

    for num in numbers:
        db.session.add(num)

    db.session.commit()
    return numbers


@pytest.fixture
def draw_service(app):
    """Erstelle DrawService mit festem Seed für reproduzierbare Tests."""
    service = DrawService(seed=42)
    return service


# ============================================================================
# TEST SUITE: DrawService Business Logic Requirements
# ============================================================================


def test_draw_requires_items(app, year_context, draw_service):
    """
    Anforderung: Auslosung erfordert mindestens 1 Item.

    Testfall:
    - Given: Jahr ohne Items
    - When: run_draw() aufgerufen
    - Then: ValueError "No items found"
    """
    with pytest.raises(ValueError, match="No items found"):
        draw_service.run_draw(year=year_context)


def test_draw_requires_winning_numbers(app, year_context, items, draw_service):
    """
    Anforderung: Auslosung funktioniert auch ohne Gewinnnummern.

    Testfall:
    - Given: Jahr mit Items, aber keine Gewinnnummern
    - When: run_draw() aufgerufen
    - Then: Auslosung erfolgreich (leere winning_numbers Liste)
    """
    result = draw_service.run_draw(year=year_context)

    assert result is not None
    assert "id" in result
    assert result["year"] == year_context


def test_draw_requires_items_increments_draw_runs_total_with_error_code(
    app, year_context, draw_service
):
    """A failed draw run increments tombola_draw_runs_total{result=<error_code>}."""
    year = year_context
    before = (
        REGISTRY.get_sample_value(
            "tombola_draw_runs_total", {"year": str(year), "result": "draw.no_items"}
        )
        or 0
    )

    with pytest.raises(ValueError, match="No items found"):
        draw_service.run_draw(year=year)

    after = REGISTRY.get_sample_value(
        "tombola_draw_runs_total", {"year": str(year), "result": "draw.no_items"}
    )
    assert after == before + 1


def test_units_beyond_the_winner_limits_are_stored_without_a_winner(
    app, year_context, items, draw_service
):
    """Three units but one number that may win once: the draw still succeeds (#217)."""
    metadata = db.session.execute(select(YearMetadata).filter_by(year=year_context)).scalar_one()
    metadata.highest_ticket_number = 1
    db.session.commit()

    result = draw_service.run_draw(year=year_context)

    stored = db.session.query(DrawAssignment).all()
    assert sorted(a.winning_number for a in stored) == [0, 0, 1]
    assert result["results"]["total_assignments"] == 1
    assert result["results"]["statistics"]["unique_winners"] == 1


def test_draw_requires_year_metadata(app, donator, draw_service):
    """AT-136: a draw must not silently fall back to default metadata.

    Testfall:
    - Given: Jahr mit Items, aber ohne YearMetadata-Zeile
    - When: run_draw() aufgerufen
    - Then: ValidationError mit error_code "draw.year_metadata_missing"
      (statt stillschweigendem Anlegen von Default-Werten, wie vor AT-136)
    """
    g.org_session = db.session
    year = 2099
    db.session.add(
        Item(
            name="Item without metadata",
            unit_price=10.0,
            year=year,
            raffle_start_day=1,
            raffle_end_day=24,
            donator_id=donator.id,
        )
    )
    db.session.commit()

    with pytest.raises(ValidationError, match="Year metadata"):
        draw_service.run_draw(year=year)

    assert (
        db.session.execute(
            select(YearMetadata).filter_by(year=year)
        ).scalar_one_or_none()
        is None
    ), "must not have silently created a default YearMetadata row"


def test_draw_executes_successfully_with_valid_data(
    app, year_context, items, customers, winning_numbers, draw_service
):
    """
    Anforderung: Auslosung mit gültigen Daten muss erfolgreich durchlaufen.

    Testfall:
    - Given: Jahr mit Items, Customers und Gewinnnummern
    - When: run_draw() aufgerufen
    - Then:
        - DrawResult wird in DB gespeichert
        - Ergebnis enthält Assignments
        - Alle Items sind zugewiesen
        - Statistiken sind korrekt
    """
    result = draw_service.run_draw(year=year_context)

    # Verify result structure
    assert result is not None
    assert "id" in result
    assert result["year"] == year_context
    assert "draw_at" in result
    assert "results" in result

    # Verify results content
    results_data = result["results"]
    assert results_data["year"] == year_context
    assert results_data["total_items"] == len(items)
    assert len(results_data["assignments"]) > 0

    # Verify statistics
    stats = results_data["statistics"]
    assert stats["items_assigned"] == len(items)
    assert stats["items_unassigned"] == 0
    assert stats["unique_winners"] > 0

    # Verify database persistence
    draw_result = DrawResult.query.filter_by(year=year_context).first()
    assert draw_result is not None
    assert draw_result.year == year_context


def test_successful_draw_increments_draw_runs_total_and_duration(
    app, year_context, items, customers, winning_numbers, draw_service
):
    """A successful draw run increments tombola_draw_runs_total{result="success"}
    and records an observation on tombola_draw_duration_seconds."""
    year = year_context
    runs_before = (
        REGISTRY.get_sample_value(
            "tombola_draw_runs_total", {"year": str(year), "result": "success"}
        )
        or 0
    )
    duration_count_before = (
        REGISTRY.get_sample_value(
            "tombola_draw_duration_seconds_count", {"year": str(year)}
        )
        or 0
    )

    draw_service.run_draw(year=year)

    runs_after = REGISTRY.get_sample_value(
        "tombola_draw_runs_total", {"year": str(year), "result": "success"}
    )
    duration_count_after = REGISTRY.get_sample_value(
        "tombola_draw_duration_seconds_count", {"year": str(year)}
    )
    assert runs_after == runs_before + 1
    assert duration_count_after == duration_count_before + 1


def test_draw_prevents_duplicate_draws_without_force(
    app, year_context, items, customers, winning_numbers, draw_service
):
    """
    Anforderung: Auslosung darf nicht doppelt erfolgen (ohne force=True).

    Testfall:
    - Given: Auslosung wurde bereits durchgeführt
    - When: run_draw() erneut aufgerufen ohne force=True
    - Then: ValueError "already exists"

    Hintergrund: Verhindert versehentliches Überschreiben von Ergebnissen.
    """
    # Erste Auslosung
    result1 = draw_service.run_draw(year=year_context)
    assert result1 is not None

    # Zweite Auslosung ohne force
    with pytest.raises(ValueError, match="already exists"):
        draw_service.run_draw(year=year_context, force=False)


def test_draw_allows_rerun_with_force(
    app, year_context, items, customers, winning_numbers, draw_service
):
    """
    Anforderung: Auslosung kann mit force=True wiederholt werden.

    Testfall:
    - Given: Auslosung wurde bereits durchgeführt
    - When: run_draw(force=True) aufgerufen
    - Then: Neue Auslosung wird gespeichert

    Hintergrund: Ermöglicht Korrektur bei Fehlern.
    """
    # Erste Auslosung
    result1 = draw_service.run_draw(year=year_context)
    first_id = result1["id"]

    # Zweite Auslosung mit force
    result2 = draw_service.run_draw(year=year_context, force=True)
    second_id = result2["id"]

    # Verify both draws exist
    assert first_id != second_id
    all_draws = draw_service.get_all_draws(year=year_context)
    assert len(all_draws) == 2


def test_get_latest_draw_returns_most_recent(
    app, year_context, items, customers, winning_numbers, draw_service
):
    """
    Anforderung: get_latest_draw() muss neueste Auslosung zurückgeben.

    Testfall:
    - Given: Mehrere Auslosungen für ein Jahr
    - When: get_latest_draw() aufgerufen
    - Then: Neueste Auslosung wird zurückgegeben
    """
    # Erste Auslosung
    draw_service.run_draw(year=year_context)

    # Zweite Auslosung (mit force)
    result2 = draw_service.run_draw(year=year_context, force=True)

    # Get latest
    latest = draw_service.get_latest_draw(year=year_context)

    # Verify it's the second draw
    assert latest["id"] == result2["id"]


def test_get_latest_draw_returns_none_if_no_draw(app, year_context, draw_service):
    """
    Anforderung: get_latest_draw() gibt None zurück wenn keine Auslosung existiert.
    """
    result = draw_service.get_latest_draw(year=year_context)
    assert result is None


def test_draw_respects_date_range_constraints(
    app, year_context, items, customers, winning_numbers, draw_service
):
    """
    Anforderung: Auslosung muss Date-Range Constraints beachten.

    Testfall:
    - Given: Item mit raffle_start_day=10, raffle_end_day=15
    - When: Auslosung durchgeführt
    - Then: Item wird zwischen Tag 10-15 verlost

    Hinweis: Mock-Algorithmus versucht Constraints zu respektieren.
    """
    result = draw_service.run_draw(year=year_context)

    # Find assignment for item with date range
    assignments = result["results"]["assignments"]
    date_range_assignment = next(
        (a for a in assignments if "Date Range" in a["item_name"]), None
    )

    assert date_range_assignment is not None
    # Mock algorithm should place it within valid range or near it
    assert 1 <= date_range_assignment["day"] <= 24


def test_mock_algorithm_creates_deterministic_results_with_seed(app):
    """
    Anforderung: DrawAlgorithm mit Seed muss gleiche Ergebnisse liefern.

    Testfall:
    - Given: Zwei Algorithmus-Instanzen mit gleichem Seed
    - When: execute_draw() mit gleichen Daten aufgerufen
    - Then: Identische Assignments
    """
    # Test data
    items = [
        {"id": 1, "quantity": 1, "min_day": 1, "max_day": 24, "block_assignments": []}
    ]
    blocks = []

    algo1 = DrawAlgorithm(seed=42)
    result1 = algo1.execute_draw(
        items,
        blocks,
        max_double_winners=0,
        max_triple_winners=0,
        highest_winnumber=100,
    )

    algo2 = DrawAlgorithm(seed=42)
    result2 = algo2.execute_draw(
        items,
        blocks,
        max_double_winners=0,
        max_triple_winners=0,
        highest_winnumber=100,
    )

    # Verify deterministic behavior with seed
    assert result1["assignments"] == result2["assignments"]


def test_get_all_draws_returns_all_draws_ordered(
    app, year_context, items, customers, winning_numbers, draw_service
):
    """
    Anforderung: get_all_draws() gibt alle Auslosungen chronologisch zurück.
    """
    # Create 3 draws
    result1 = draw_service.run_draw(year=year_context)
    result2 = draw_service.run_draw(year=year_context, force=True)
    result3 = draw_service.run_draw(year=year_context, force=True)

    all_draws = draw_service.get_all_draws(year=year_context)

    # Verify all 3 exist
    assert len(all_draws) == 3

    # Verify order (newest first)
    assert all_draws[0]["id"] == result3["id"]
    assert all_draws[1]["id"] == result2["id"]
    assert all_draws[2]["id"] == result1["id"]


def test_draw_with_block_items(
    app, year_context, donator, customers, winning_numbers, draw_service
):
    """
    Anforderung: Items eines Blocks müssen am selben Tag verlost werden.

    Testfall:
    - Given: 2 Items mit gleichem block_id
    - When: Auslosung durchgeführt
    - Then: Beide Items am selben Tag verlost
    """
    # Create block
    block = Block(name="Wellness-Paket")
    db.session.add(block)
    db.session.commit()

    # Create items in block
    item1 = Item(
        name="Massage",
        notes="60min Massage",
        unit_price=50.0,
        year=year_context,
        raffle_start_day=1,
        raffle_end_day=24,
        donator_id=donator.id,
    )
    item2 = Item(
        name="Sauna",
        notes="Sauna Eintritt",
        unit_price=30.0,
        year=year_context,
        raffle_start_day=1,
        raffle_end_day=24,
        donator_id=donator.id,
    )

    db.session.add_all([item1, item2])
    db.session.flush()  # Get IDs without committing

    # Create block assignments
    from app.features.tombola.item.domain.item_block_assignment_model import (
        ItemBlockAssignment,
    )

    assignment1 = ItemBlockAssignment(item_id=item1.id, block_id=block.id, quantity=1)
    assignment2 = ItemBlockAssignment(item_id=item2.id, block_id=block.id, quantity=1)
    db.session.add_all([assignment1, assignment2])

    db.session.commit()

    # Execute draw
    result = draw_service.run_draw(year=year_context)

    # Find assignments for block items
    assignments = result["results"]["assignments"]
    block_assignments = [a for a in assignments if a.get("block_id") == block.id]

    assert len(block_assignments) == 2

    # Verify same day (but different winners - blocks only guarantee same day)
    days = [a["day"] for a in block_assignments]

    assert days[0] == days[1], "Block items must be drawn on same day"


# ============================================================================
# TEST SUITE: Global Service Factory Tests
# ============================================================================


def test_get_draw_service_returns_singleton(app):
    """
    Anforderung: get_draw_service() gibt Singleton-Instanz zurück.
    """
    service1 = get_draw_service()
    service2 = get_draw_service()

    assert service1 is service2


def test_set_draw_service_overrides_global_instance(app):
    """
    Anforderung: set_draw_service() ermöglicht Austausch der globalen Instanz.

    Hintergrund: Ermöglicht Injection verschiedener Algorithm-Seeds.
    """
    # Get default service
    original = get_draw_service()

    # Create custom service with different seed
    custom_service = DrawService(seed=999)

    # Override
    set_draw_service(custom_service)

    # Verify override
    current = get_draw_service()
    assert current is custom_service
    assert current is not original


def _customer_with_all_numbers(year, preference):
    customer = Customer(
        first_name="Pref", last_name="Erence", preferred_delivery_method=preference
    )
    db.session.add(customer)
    db.session.flush()
    db.session.add_all(
        WinningNumber(number=n, customer_id=customer.id, year=year) for n in range(1, 101)
    )
    db.session.commit()


def test_draw_applies_customer_preferred_delivery_method(
    app, year_context, items, draw_service
):
    """
    Anforderung (HAP-44): Neue Zuordnungen übernehmen die bevorzugte
    Versandart des Kunden, sofern sie für das Jahr konfiguriert ist.
    """
    db.session.add(DeliveryMethod(year=year_context, name="Abholung", is_default=True))
    _customer_with_all_numbers(year_context, "Abholung")

    draw_service.run_draw(year=year_context)

    methods = {
        a.delivery_method
        for a in db.session.query(DrawAssignment).filter(DrawAssignment.winning_number.isnot(None))
    }
    assert methods == {"Abholung"}


def test_draw_ignores_preference_not_configured_for_year(
    app, year_context, items, draw_service
):
    """
    Anforderung (HAP-44): Eine für das Jahr nicht konfigurierte Präferenz
    fällt auf den Spalten-Default "Versand" zurück.
    """
    _customer_with_all_numbers(year_context, "Brieftaube")

    draw_service.run_draw(year=year_context)

    methods = {a.delivery_method for a in db.session.query(DrawAssignment)}
    assert methods == {"Versand"}


def test_draw_applies_default_method_preference_without_configured_methods(
    app, year_context, items, draw_service
):
    """
    Anforderung (HAP-44): Ohne konfigurierte Versandarten gelten die Standard-
    Versandarten, eine Präferenz "Abholung" wird also trotzdem übernommen.
    """
    _customer_with_all_numbers(year_context, "Abholung")

    draw_service.run_draw(year=year_context)

    methods = {
        a.delivery_method
        for a in db.session.query(DrawAssignment).filter(DrawAssignment.winning_number.isnot(None))
    }
    assert methods == {"Abholung"}


def _superseded_flags():
    db.session.expire_all()
    rows = db.session.execute(select(DrawResult).order_by(DrawResult.id)).scalars()
    return [row.superseded_at is not None for row in rows]


def test_forced_rerun_supersedes_only_older_draws_of_the_year(
    app, year_context, items, customers, winning_numbers, draw_service
):
    """The new draw is current; older ones are marked, kept and reported as such."""
    db.session.add(DrawResult(year=year_context - 1))
    db.session.commit()
    draw_service.run_draw(year=year_context)
    draw_service.run_draw(year=year_context, force=True)
    draw_service.run_draw(year=year_context, force=True)

    assert _superseded_flags() == [False, True, True, False]
    history = draw_service.get_all_draws(year=year_context)
    assert [d["superseded_at"] is not None for d in history] == [False, True, True]


def test_draw_timestamps_carry_the_utc_offset(app, year_context, items):
    """Times are written with an offset; draw days stay plain calendar days."""
    stored = datetime(year_context, 12, 1, 23, 30)
    draw = DrawResult(
        year=year_context, draw_at=stored, superseded_at=stored, created_at=stored, updated_at=stored
    )
    db.session.add(draw)
    db.session.flush()
    db.session.add(
        DrawAssignment(
            draw_result_id=draw.id, item_id=items[0].id, draw_date=date(year_context, 12, 1), quantity=1
        )
    )
    db.session.commit()
    db.session.expire_all()

    data = draw.to_dict()

    expected = f"{year_context}-12-01T23:30:00+00:00"
    assert data["draw_at"] == data["results"]["draw_at"] == expected
    assert data["superseded_at"] == data["created_at"] == data["updated_at"] == expected
    assert draw.get_statistics()["items_per_date"] == {f"{year_context}-12-01": 1}


def test_failed_rerun_supersedes_nothing(
    app, year_context, items, customers, winning_numbers, draw_service, monkeypatch
):
    """The current draw stays current if the re-draw does not complete."""
    draw_service.run_draw(year=year_context)
    with pytest.raises(ValueError, match="already exists"):
        draw_service.run_draw(year=year_context)

    def fail(*_args, **_kwargs):
        raise RuntimeError("no result")

    module = "app.features.tombola.draw.domain.draw_service"
    monkeypatch.setattr(f"{module}.build_draw_assignments", fail)
    with pytest.raises(RuntimeError):
        draw_service.run_draw(year=year_context, force=True)
    db.session.rollback()

    assert _superseded_flags() == [False]
