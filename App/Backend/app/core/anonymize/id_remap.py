"""D3: give technical ids (integer / UUID primary keys) new values on every run.

Runs inside the schema's transaction. All foreign keys that reference a
remapped table (in any schema) are dropped, the primary key and every
referencing column are rewritten through a temporary old->new map, the foreign
keys are recreated from their original definitions, and identity/serial
sequences are reset to the new maximum. References that are not declared as
foreign keys are listed in ``config.NON_FK_ID_REFERENCES``.

New integer ids are a random permutation of ``max(old)+1 .. max(old)+n``, so
no original id survives and the order of the new ids carries no information.
"""

import random
import uuid

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.anonymize import config

_RANDOM = random.SystemRandom()
_TYPES = {"integer", "bigint", "smallint", "uuid"}


def _pk(conn: Connection, schema: str, table: str) -> tuple[str, str] | None:
    rows = conn.execute(
        text(
            "SELECT a.attname, format_type(a.atttypid, a.atttypmod) "
            "FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid "
            "AND a.attnum = ANY(i.indkey) WHERE i.indisprimary "
            "AND i.indrelid = to_regclass(:r)"
        ),
        {"r": f'"{schema}"."{table}"'},
    ).all()
    if len(rows) != 1 or rows[0][1] not in _TYPES:
        return None
    return rows[0][0], rows[0][1]


def _referencing_fks(
    conn: Connection, schema: str, table: str
) -> list[tuple[str, str, str, str]]:
    rows = conn.execute(
        text(
            "SELECT c.conname, c.conrelid::regclass::text, pg_get_constraintdef(c.oid), "
            "a.attname FROM pg_constraint c JOIN pg_attribute a "
            "ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1] "
            "WHERE c.contype = 'f' AND c.confrelid = to_regclass(:r) "
            "AND array_length(c.conkey, 1) = 1"
        ),
        {"r": f'"{schema}"."{table}"'},
    ).all()
    return [(str(a), str(b), str(c), str(d)) for a, b, c, d in rows]


def _new_values(old: list, pk_type: str) -> list:
    if pk_type == "uuid":
        return [uuid.uuid4() for _ in old]
    top = max(old)
    fresh = list(range(top + 1, top + 1 + len(old)))
    _RANDOM.shuffle(fresh)
    return fresh


def remap_schema_ids(
    conn: Connection, schema: str, tables: list[str], org_schemas: list[str]
) -> int:
    """Remap the single-column integer/UUID primary keys of ``tables``.

    Args:
        conn: Connection inside the schema's transaction.
        schema: Concrete schema of ``tables``.
        tables: Tables to remap (excluded tables already filtered out).
        org_schemas: All ``org_*`` schemas (targets of non-FK references).

    Returns:
        Number of rows whose id changed.
    """
    plans = []
    for table in tables:
        pk = _pk(conn, schema, table)
        if pk is None:
            continue
        old: list = list(
            conn.execute(text(f'SELECT "{pk[0]}" FROM "{schema}"."{table}"')).scalars()  # nosec B608
        )
        plans.append((table, pk, old, _referencing_fks(conn, schema, table)))
    fks = {
        (name, rel): (definition, col)
        for _, _, _, refs in plans
        for name, rel, definition, col in refs
    }
    for name, rel in fks:
        conn.execute(text(f'ALTER TABLE {rel} DROP CONSTRAINT "{name}"'))
    changed = 0
    for table, (col, pk_type), old, refs in plans:
        if not old:
            continue
        conn.execute(text("DROP TABLE IF EXISTS _anon_id_map"))
        conn.execute(
            text(
                f"CREATE TEMP TABLE _anon_id_map (old {pk_type} PRIMARY KEY, new {pk_type})"
            )
        )
        conn.execute(
            text("INSERT INTO _anon_id_map (old, new) VALUES (:o, :n)"),
            [
                {"o": o, "n": n}
                for o, n in zip(old, _new_values(old, pk_type), strict=True)
            ],
        )
        targets = [(f'"{schema}"."{table}"', col)]
        targets += [(rel, ref_col) for _, rel, _, ref_col in refs]
        for ref_scope, ref_table, ref_col in config.NON_FK_ID_REFERENCES.get(
            (schema if schema == "public" else "org_*", table), ()
        ):
            schemas = org_schemas if ref_scope == "org_*" else [ref_scope]
            for ref_schema in schemas:
                if conn.execute(
                    text("SELECT to_regclass(:r)"),
                    {"r": f'"{ref_schema}"."{ref_table}"'},
                ).scalar():
                    targets.append((f'"{ref_schema}"."{ref_table}"', ref_col))
        for rel, ref_col in targets:
            conn.execute(
                text(
                    f'UPDATE {rel} AS t SET "{ref_col}" = m.new FROM _anon_id_map m '  # nosec B608
                    f'WHERE t."{ref_col}" = m.old'
                )
            )
        conn.execute(text("DROP TABLE _anon_id_map"))
        if pk_type != "uuid":
            conn.execute(
                text(
                    f'SELECT setval(seq, (SELECT max("{col}") FROM "{schema}"."{table}")) '  # nosec B608
                    "FROM pg_get_serial_sequence(:r, :c) AS seq WHERE seq IS NOT NULL"
                ),
                {"r": f'"{schema}"."{table}"', "c": col},
            )
        changed += len(old)
    for (name, rel), (definition, _) in fks.items():
        conn.execute(text(f'ALTER TABLE {rel} ADD CONSTRAINT "{name}" {definition}'))
    return changed
