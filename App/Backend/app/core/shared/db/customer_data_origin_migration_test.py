"""Tests for revision ``f6b2d9c4e871``: existing customers get their data origin."""

import importlib.util
import uuid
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
    / "f6b2d9c4e871_add_data_origin_to_customer.py"
)


def _run(engine, step: str) -> None:
    """Run ``upgrade`` or ``downgrade`` of the migration on an organization schema."""
    spec = importlib.util.spec_from_file_location("data_origin_migration", _MIGRATION_PATH)
    assert spec is not None
    assert spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    with (
        engine.begin() as connection,
        Operations.context(MigrationContext.configure(connection)),
    ):
        getattr(migration, step)()


def test_upgrade_marks_only_customers_with_a_portal_link(app, test_organization):
    """Without a link the origin stays unknown: a deleted login clears the link too."""
    links = {1: uuid.uuid4(), 2: None}
    with app.app_context():
        engine = get_org_engine(test_organization["id"])
        _run(engine, "downgrade")
        try:
            with engine.begin() as connection:
                for customer_id, account_id in links.items():
                    connection.execute(
                        text(
                            "INSERT INTO customer (id, first_name, last_name, "
                            "portal_account_id, created_at, updated_at) "
                            "VALUES (:id, 'A', 'B', :account, :at, :at)"
                        ),
                        {"id": customer_id, "account": account_id, "at": datetime(2025, 11, 1)},
                    )
        finally:
            _run(engine, "upgrade")
        with engine.connect() as connection:
            rows = connection.execute(text("SELECT id, data_origin FROM customer"))
            origins = {row.id: row.data_origin for row in rows}
        assert origins == {1: "customer", 2: None}
