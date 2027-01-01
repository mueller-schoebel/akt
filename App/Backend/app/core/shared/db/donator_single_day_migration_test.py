"""Tests for revision ``b4e7d1f92a68``: existing donors get the single-day switch, off.

It also adds ``draw_result.single_day_donator_ids``, NULL for draws that exist already.
"""

import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text

from app.core.shared.db.org_engine import get_org_engine

# `App/Backend`: four levels up from this file (db/ -> shared/ -> core/ -> app/).
_MIGRATION_PATH = (
    Path(__file__).resolve().parents[4]
    / "migrations"
    / "versions"
    / "b4e7d1f92a68_add_raffle_items_on_single_day_to_donators.py"
)


def _run(engine, step: str) -> None:
    """Run ``upgrade`` or ``downgrade`` of the migration on an organization schema."""
    spec = importlib.util.spec_from_file_location("donator_single_day_migration", _MIGRATION_PATH)
    assert spec is not None
    assert spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with (
        engine.begin() as connection,
        Operations.context(MigrationContext.configure(connection)),
    ):
        getattr(migration, step)()


def test_existing_donators_get_the_switch_off(app, test_organization):
    """Downgrade drops the column; upgrade adds it with ``false`` for existing rows."""
    with app.app_context():
        engine = get_org_engine(test_organization["id"])
        _run(engine, "downgrade")
        try:
            with engine.begin() as connection:
                schema = connection.execute(text("SELECT current_schema()")).scalar()
                columns = {c["name"] for c in inspect(connection).get_columns("donators", schema)}
                assert "raffle_items_on_single_day" not in columns
                columns = {c["name"] for c in inspect(connection).get_columns("draw_result", schema)}
                assert "single_day_donator_ids" not in columns
                connection.execute(text("INSERT INTO donators (id, name) VALUES (1, 'Old')"))
                connection.execute(
                    text(
                        "INSERT INTO draw_result (id, year, draw_at, total_items, total_assigned, "
                        "created_at, updated_at) VALUES (1, 2026, now(), 0, 0, now(), now())"
                    )
                )
        finally:
            _run(engine, "upgrade")
        with engine.connect() as connection:
            value = connection.execute(
                text("SELECT raffle_items_on_single_day FROM donators WHERE id = 1")
            ).scalar_one()
            recorded = connection.execute(
                text("SELECT single_day_donator_ids FROM draw_result WHERE id = 1")
            ).scalar_one()
        assert value is False
        assert recorded is None
