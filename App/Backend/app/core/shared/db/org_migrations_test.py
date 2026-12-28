"""Tests for the org-schema migration runner."""

import uuid

from sqlalchemy import inspect, text

from app.core.shared.db.org_engine import dispose_org_engine, get_org_engine
from app.core.shared.db.org_migrations import apply_org_migrations


class TestApplyOrgMigrations:
    """Test cases for apply_org_migrations."""

    def test_creates_schema_if_missing(self, app):
        """Test that apply_org_migrations creates the org's schema."""
        with app.app_context():
            org_id = uuid.uuid4()
            schema_name = f"org_{str(org_id).replace('-', '_')}"

            apply_org_migrations(org_id)

            engine = get_org_engine(org_id)
            with engine.connect() as conn:
                result = conn.execute(
                    text(
                        "SELECT schema_name FROM information_schema.schemata "
                        "WHERE schema_name = :name"
                    ),
                    {"name": schema_name},
                )
                assert result.fetchone() is not None

            self._cleanup(org_id, schema_name)

    def test_creates_all_business_tables_in_org_schema(self, app):
        """Test that every business table exists in the org's schema after migration."""
        with app.app_context():
            org_id = uuid.uuid4()
            schema_name = f"org_{str(org_id).replace('-', '_')}"

            apply_org_migrations(org_id)

            engine = get_org_engine(org_id)
            inspector = inspect(engine)
            tables = set(inspector.get_table_names(schema=schema_name))

            expected = {
                "items",
                "item_block_assignments",
                "blocks",
                "customer",
                "winning_number",
                "donators",
                "draw_result",
                "draw_assignments",
                "year_metadata",
            }
            assert expected <= tables

            self._cleanup(org_id, schema_name)

    def test_idempotent_when_run_twice(self, app):
        """Test that applying migrations twice for the same org does not error."""
        with app.app_context():
            org_id = uuid.uuid4()
            schema_name = f"org_{str(org_id).replace('-', '_')}"

            apply_org_migrations(org_id)
            apply_org_migrations(org_id)  # Should not raise

            self._cleanup(org_id, schema_name)

    def test_two_orgs_get_independent_schemas(self, app):
        """Test that two organizations' migrated schemas are fully independent."""
        with app.app_context():
            org_id_a = uuid.uuid4()
            org_id_b = uuid.uuid4()
            schema_a = f"org_{str(org_id_a).replace('-', '_')}"
            schema_b = f"org_{str(org_id_b).replace('-', '_')}"

            apply_org_migrations(org_id_a)
            apply_org_migrations(org_id_b)

            engine_a = get_org_engine(org_id_a)
            with engine_a.connect() as conn:
                conn.execute(
                    text(
                        "INSERT INTO donators (name) VALUES ('Only in org A')"
                    )
                )
                conn.commit()
                count_a = conn.execute(
                    text("SELECT COUNT(*) FROM donators")
                ).scalar()
                assert count_a == 1

            engine_b = get_org_engine(org_id_b)
            with engine_b.connect() as conn:
                count_b = conn.execute(
                    text("SELECT COUNT(*) FROM donators")
                ).scalar()
                assert count_b == 0

            self._cleanup(org_id_a, schema_a)
            self._cleanup(org_id_b, schema_b)

    @staticmethod
    def _cleanup(org_id, schema_name):
        """Drop a test org's schema and dispose its cached engine."""
        engine = get_org_engine(org_id)
        with engine.connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
            conn.commit()
        dispose_org_engine(org_id)
