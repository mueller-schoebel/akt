"""Anonymize one table inside an open transaction."""

from collections.abc import Callable
from datetime import datetime

from sqlalchemy import DateTime, MetaData, Table, bindparam, delete, select, update
from sqlalchemy.engine import Connection

from app.core.anonymize import config
from app.core.anonymize.rule_spec import ColumnRule, RuleKind
from app.core.anonymize.value_transform import JSON_KEY_RULES, ValueTransformer
from app.core.shared.exceptions import ValidationError

# Returns the new values for all REGEN_SECRET columns of one row.
SecretFactory = Callable[[], dict[str, str]]
_PASSIVE = {RuleKind.KEEP, RuleKind.KEEP_PATH, RuleKind.DELETE_ROWS}
# Rules whose output does not depend on the input (constants / fresh secrets):
# equality with the old value on a re-run is not a leak.
_INPUT_FREE = {RuleKind.UNUSABLE_HASH, RuleKind.DUMMY_TEXT, RuleKind.REGEN_SECRET}


def _leaf_strings(value) -> set[str]:
    if isinstance(value, dict):
        return (
            set().union(*(_leaf_strings(v) for v in value.values())) if value else set()
        )
    return {value} if isinstance(value, str) and value else set()


def _leaks(spec: ColumnRule, old, new) -> bool:
    """D16 (a): a transformed value must not carry its original value."""
    if spec.rule.kind in _PASSIVE | _INPUT_FREE or old in (None, ""):
        return False
    if spec.rule.kind is RuleKind.JSON_MAP:
        if not isinstance(old, dict):
            return False
        keep = {k for k, r in JSON_KEY_RULES.items() if r == "KEEP"}
        old_leaves = _leaf_strings({k: v for k, v in old.items() if k not in keep})
        return bool(old_leaves & _leaf_strings(new))
    return bool(new == old)


def anonymize_table(
    conn: Connection,
    schema: str,
    name: str,
    rules: dict[str, ColumnRule],
    transformer: ValueTransformer,
    new_secrets: SecretFactory,
) -> int:
    """Apply a table's column rules to all of its rows.

    Args:
        conn: Connection inside the schema's transaction.
        schema: Concrete schema (``public`` or ``org_<uuid>``).
        name: Table name.
        rules: Column rules of the table.
        transformer: Value replacement engine of this run.
        new_secrets: Produces fresh claim secrets for REGEN_SECRET columns.

    Returns:
        Number of rows changed or deleted.

    Raises:
        ValidationError: If the table has no single-column primary key.
    """
    table = Table(name, MetaData(), schema=schema, autoload_with=conn)
    if any(r.rule.kind is RuleKind.DELETE_ROWS for r in rules.values()):
        return conn.execute(delete(table)).rowcount
    truncate = config.TIMESTAMP_MODE == "truncate_day"
    targets = {
        col: r
        for col, r in rules.items()
        if r.rule.kind not in _PASSIVE
        or (truncate and isinstance(table.c[col].type, DateTime))
    }
    if not targets:
        return 0
    pks = list(table.primary_key.columns)
    if len(pks) != 1:
        raise ValidationError(
            f"Table {schema}.{name} needs a single-column primary key",
            error_code="anonymize.table_without_pk",
        )
    pk = pks[0]
    cols = [pk, *(table.c[c] for c in targets)]
    changes = []
    for row in conn.execute(select(*cols)).mappings():
        values = _row_values(row, targets, name, transformer, new_secrets, truncate)
        if any(_leaks(targets[c], row[c], v) for c, v in values.items()):
            raise ValidationError(
                f"Original value survived in {schema}.{name}",
                error_code="anonymize.leak_detected",
            )
        changes.append(
            {"_pk": row[pk.name], **{f"v_{k}": v for k, v in values.items()}}
        )
    if changes:
        stmt = (
            update(table)
            .where(pk == bindparam("_pk"))
            .values({c: bindparam(f"v_{c}") for c in targets})
        )
        conn.execute(stmt, changes)
    return len(changes)


def _row_values(row, targets, table, transformer, new_secrets, truncate) -> dict:
    secrets = None
    out = {}
    for col, spec in targets.items():
        if spec.rule.kind is RuleKind.REGEN_SECRET:
            secrets = secrets or new_secrets()
            out[col] = secrets[col]
        elif spec.rule.kind in _PASSIVE:
            value = row[col]
            out[col] = (
                value.replace(hour=0, minute=0, second=0, microsecond=0)
                if (truncate and isinstance(value, datetime))
                else value
            )
        else:
            out[col] = transformer.transform(spec.rule, row[col], table, col)
    return out
