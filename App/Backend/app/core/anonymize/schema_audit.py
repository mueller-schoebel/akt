"""Compare a live database schema against the rule list (completeness gate)."""

import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.anonymize.rules import (
    IGNORED_TABLES,
    SCOPE_ORG,
    SCOPE_PUBLIC,
    rules_for_scope,
    scope_of_schema,
)

ORG_SCHEMA_PATTERN = re.compile(r"^org_[0-9a-f]{8}(_[0-9a-f]{4}){4}[0-9a-f]{8}$")


def list_schemas(conn: Connection) -> list[str]:
    """Return ``public`` plus all ``org_<uuid>`` schemas of the connected database."""
    names = [str(r[0]) for r in conn.execute(text("SELECT nspname FROM pg_namespace"))]
    return ["public", *sorted(n for n in names if ORG_SCHEMA_PATTERN.match(n))]


def live_columns(conn: Connection, schema: str) -> dict[str, set[str]]:
    """Return ``{table: {columns}}`` of base tables in a schema (without alembic tables)."""
    rows = conn.execute(
        text(
            "SELECT c.table_name, c.column_name FROM information_schema.columns c "
            "JOIN information_schema.tables t USING (table_schema, table_name) "
            "WHERE c.table_schema = :s AND t.table_type = 'BASE TABLE'"
        ),
        {"s": schema},
    )
    out: dict[str, set[str]] = {}
    for table, column in rows:
        if table not in IGNORED_TABLES:
            out.setdefault(table, set()).add(column)
    return out


def find_unclassified(conn: Connection) -> list[str]:
    """List live ``schema.table.column`` entries that have no rule (no PII decision yet).

    Args:
        conn: Connection to the database to audit.

    Returns:
        Sorted list; empty when every live column is covered by the rule list.
    """
    missing = []
    for schema in list_schemas(conn):
        rules = rules_for_scope(scope_of_schema(schema))
        for table, columns in live_columns(conn, schema).items():
            known = rules.get(table, {})
            missing += [f"{schema}.{table}.{c}" for c in columns if c not in known]
    return sorted(missing)


def find_stale_rules(conn: Connection) -> list[str]:
    """List rules for columns that do not exist in the live schema (reverse check).

    Args:
        conn: Connection to a database migrated to head (one org schema at least).

    Returns:
        Sorted ``scope.table.column`` entries present in rules but not in the database.
    """
    schemas = list_schemas(conn)
    live = {
        SCOPE_PUBLIC: live_columns(conn, "public"),
        SCOPE_ORG: live_columns(conn, schemas[1]) if len(schemas) > 1 else {},
    }
    stale = []
    for scope, tables in live.items():
        for table, cols in rules_for_scope(scope).items():
            stale += [
                f"{scope}.{table}.{c}"
                for c in cols
                if c not in tables.get(table, set())
            ]
    return sorted(stale)
