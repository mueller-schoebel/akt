"""Safeguard (2): every live column must have a rule; rules must match the schema."""

import pytest
from sqlalchemy import text

from app.core.anonymize.schema_audit import (
    find_stale_rules,
    find_unclassified,
    list_schemas,
)
from app.core.anonymize.staging_constants import ORG_SCHEMA


def test_every_alembic_column_has_a_rule(staging_engine):
    """Fails when a migration adds a column without a PII decision in the rule list."""
    with staging_engine.connect() as conn:
        assert list_schemas(conn) == ["public", ORG_SCHEMA]
        assert find_unclassified(conn) == []


def test_rules_do_not_reference_missing_columns(staging_engine):
    with staging_engine.connect() as conn:
        assert find_stale_rules(conn) == []


@pytest.mark.parametrize(
    ("schema", "table"), [("public", "user"), (ORG_SCHEMA, "customer")]
)
def test_new_column_is_reported(staging_engine, schema, table):
    with staging_engine.begin() as conn:
        conn.execute(text(f'ALTER TABLE {schema}."{table}" ADD COLUMN shoe_size text'))
        assert find_unclassified(conn) == [f"{schema}.{table}.shoe_size"]


def test_new_table_is_reported(staging_engine):
    with staging_engine.begin() as conn:
        conn.execute(text(f"CREATE TABLE {ORG_SCHEMA}.surprise (id int, secret text)"))
        assert find_unclassified(conn) == [
            f"{ORG_SCHEMA}.surprise.id",
            f"{ORG_SCHEMA}.surprise.secret",
        ]
