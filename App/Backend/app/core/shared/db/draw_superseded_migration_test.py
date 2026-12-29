"""Tests for revision ``d3b8f0a62c17``: existing draws get their supersession marker."""

import importlib.util
from datetime import datetime
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text

from app.core.shared.db.org_engine import get_org_engine

# `App/Backend`: four levels up from this file (db/ -> shared/ -> core/ -> app/).
_MIGRATION_PATH = (
    Path(__file__).resolve().parents[4]
    / "migrations"
    / "versions"
    / "d3b8f0a62c17_add_superseded_at_to_draw_result.py"
)
FIRST = datetime(2025, 11, 1, 10)
SECOND = datetime(2025, 11, 2, 10)


def _run(engine, step: str) -> None:
    """Run ``upgrade`` or ``downgrade`` of the migration on an organization schema."""
    spec = importlib.util.spec_from_file_location("superseded_migration", _MIGRATION_PATH)
    assert spec is not None
    assert spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with (
        engine.begin() as connection,
        Operations.context(MigrationContext.configure(connection)),
    ):
        getattr(migration, step)()


def test_upgrade_marks_all_but_the_newest_draw_of_each_year(app, test_organization):
    """Equal timestamps are ordered by id; no draw is removed."""
    # id -> (year, draw_at); ids are not in time order on purpose.
    draws = {
        1: (2025, SECOND),
        2: (2025, SECOND),
        3: (2025, FIRST),
        4: (2024, FIRST),
    }
    with app.app_context():
        engine = get_org_engine(test_organization["id"])
        _run(engine, "downgrade")
        try:
            with engine.begin() as connection:
                for draw_id, (year, draw_at) in draws.items():
                    connection.execute(
                        text(
                            "INSERT INTO draw_result (id, year, draw_at, total_items, "
                            "total_assigned, created_at, updated_at) "
                            "VALUES (:id, :year, :at, 0, 0, :at, :at)"
                        ),
                        {"id": draw_id, "year": year, "at": draw_at},
                    )
        finally:
            _run(engine, "upgrade")
        with engine.connect() as connection:
            rows = connection.execute(text("SELECT id, superseded_at FROM draw_result"))
            marked = {row.id: row.superseded_at for row in rows}
        assert marked == {1: SECOND, 2: None, 3: SECOND, 4: None}
