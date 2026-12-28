"""Aggregated rule list: per scope (``public`` / ``org_*``), table and column."""

from app.core.anonymize.rule_spec import ColumnRule, TableRules, build_column_rule
from app.core.anonymize.rules_legacy import LEGACY_RULES
from app.core.anonymize.rules_org import ORG_RULES
from app.core.anonymize.rules_public import PUBLIC_RULES

SCOPE_PUBLIC = "public"
SCOPE_ORG = "org_*"
LEGACY_TABLES = frozenset(LEGACY_RULES)
IGNORED_TABLES = frozenset({"alembic_version", "alembic_version_org"})

ScopeRules = dict[str, dict[str, ColumnRule]]


def _build(source: TableRules) -> ScopeRules:
    return {
        table: {col: build_column_rule(cat, rule) for col, (cat, rule) in cols.items()}
        for table, cols in source.items()
    }


def rules_for_scope(scope: str) -> ScopeRules:
    """Return all column rules of a scope (``public`` includes legacy tables).

    Args:
        scope: ``SCOPE_PUBLIC`` or ``SCOPE_ORG``.

    Returns:
        ``{table: {column: ColumnRule}}``.
    """
    if scope == SCOPE_ORG:
        return _build(ORG_RULES)
    return {**_build(PUBLIC_RULES), **_build(LEGACY_RULES)}


def scope_of_schema(schema: str) -> str:
    """Map a concrete schema name to its rule scope."""
    return SCOPE_PUBLIC if schema == "public" else SCOPE_ORG
