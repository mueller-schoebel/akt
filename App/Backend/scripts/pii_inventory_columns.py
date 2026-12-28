#!/usr/bin/env python3
"""List every table/column of the app as ``schema|table|column|type|nullable`` rows.

Two sources, used to cross-check the PII inventory (AT-259,
``Docs/documentation/ops/security/pii-inventory/``):

* ``--source models``: reads the SQLAlchemy metadata (``db.metadatas``).
  Needs no database. Default bind -> ``public``, ``org`` bind -> ``org_*``.
* ``--source db``: introspects a Postgres built from the Alembic migrations
  (``flask db upgrade default@head`` plus ``apply_org_migrations``). Needs
  ``DATABASE_URL``. All ``org_*`` schemas are collapsed into ``org_*`` and
  must be identical, otherwise the script exits with 1.

Not part of lint/CI: the inventory documents are static Markdown.
"""

import argparse
import sys

from sqlalchemy import inspect

from app import create_app, db

IGNORED_TABLES = {"alembic_version", "alembic_version_org"}


def rows_from_models() -> set[tuple[str, str, str, str, str]]:
    """Collect rows from the declared SQLAlchemy models."""
    rows = set()
    for bind_key, metadata in db.metadatas.items():
        schema = "org_*" if bind_key == "org" else "public"
        for table in metadata.tables.values():
            for col in table.columns:
                rows.add(
                    (schema, table.name, col.name, str(col.type), str(col.nullable))
                )
    return rows


def rows_from_db() -> set[tuple[str, str, str, str, str]]:
    """Collect rows from a live Postgres, collapsing identical org schemas."""
    insp = inspect(db.engine)
    per_schema: dict[str, set[tuple[str, str, str, str]]] = {}
    for schema in insp.get_schema_names():
        if schema != "public" and not schema.startswith("org_"):
            continue
        cols = set()
        for table in insp.get_table_names(schema=schema):
            if table in IGNORED_TABLES:
                continue
            for col in insp.get_columns(table, schema=schema):
                cols.add((table, col["name"], str(col["type"]), str(col["nullable"])))
        per_schema[schema] = cols
    org_sets = [c for s, c in per_schema.items() if s.startswith("org_")]
    if any(c != org_sets[0] for c in org_sets):
        print("org schemas differ", file=sys.stderr)
        sys.exit(1)
    rows = {("public", *c) for c in per_schema.get("public", set())}
    if org_sets:
        rows |= {("org_*", *c) for c in org_sets[0]}
    return rows


def main() -> None:
    """Print rows or, with ``--diff``, the table/column differences."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=["models", "db"], default="models")
    parser.add_argument(
        "--diff", action="store_true", help="compare models against db (names only)"
    )
    args = parser.parse_args()
    app = create_app("development")
    with app.app_context():
        if args.diff:
            names = lambda rs: {r[:3] for r in rs}  # noqa: E731
            models, live = names(rows_from_models()), names(rows_from_db())
            for label, only in (
                ("only in models", models - live),
                ("only in db", live - models),
            ):
                for row in sorted(only):
                    print(label, "|".join(row))
            print(f"models={len(models)} db={len(live)} identical={models == live}")
            return
        rows = rows_from_models() if args.source == "models" else rows_from_db()
        for row in sorted(rows):
            print("|".join(row))


if __name__ == "__main__":
    main()
