"""Consistency of the rule list itself and with the PII inventory documents (AT-259)."""

from pathlib import Path

import pytest

from app.core.anonymize import config
from app.core.anonymize.rule_spec import CATEGORIES, RuleKind, parse_rule
from app.core.anonymize.rules import (
    LEGACY_TABLES,
    SCOPE_ORG,
    SCOPE_PUBLIC,
    rules_for_scope,
)
from app.core.shared.exceptions import ValidationError

INVENTORY = (
    Path(__file__).resolve().parents[5]
    / "Docs/documentation/ops/security/pii-inventory"
)


def test_all_rules_parse_with_known_categories():
    for scope in (SCOPE_PUBLIC, SCOPE_ORG):
        for table, cols in rules_for_scope(scope).items():
            for col, spec in cols.items():
                assert spec.category in CATEGORIES, (table, col)


def test_unknown_rule_is_rejected():
    with pytest.raises(ValidationError) as exc:
        parse_rule("SHRED(all)")
    assert exc.value.error_code == "anonymize.rule_unknown"


def test_delete_rows_tables_only_mix_with_keep():
    for scope in (SCOPE_PUBLIC, SCOPE_ORG):
        for table, cols in rules_for_scope(scope).items():
            kinds = {s.rule.kind for s in cols.values()}
            if RuleKind.DELETE_ROWS in kinds:
                assert kinds <= {RuleKind.DELETE_ROWS, RuleKind.KEEP}, table


def test_secrets_never_survive():
    """Credentials are regenerated, replaced or deleted - never KEEP."""
    for scope in (SCOPE_PUBLIC, SCOPE_ORG):
        for table, cols in rules_for_scope(scope).items():
            for col, spec in cols.items():
                if spec.category == "CRED":
                    assert spec.rule.kind is not RuleKind.KEEP, (table, col)


def test_plz_rule_argument_matches_decision_constant():
    for scope in (SCOPE_PUBLIC, SCOPE_ORG):
        for cols in rules_for_scope(scope).values():
            for spec in cols.values():
                if spec.rule.kind is RuleKind.GENERALIZE:
                    assert spec.rule.arg == f"plz,{config.PLZ_KEEP_DIGITS}"


def _inventory_rows():
    for path in sorted(INVENTORY.glob("*.md")):
        for line in path.read_text(encoding="utf8").splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if (
                line.startswith("|")
                and len(cells) == 8
                and cells[0] in {"public", "org_*"}
            ):
                yield cells


@pytest.mark.skipif(not INVENTORY.is_dir(), reason="inventory docs not in checkout")
def test_code_rules_match_inventory_tables_exactly():
    """AT-259 tables and AT-260 code must agree on (column, category, rule)."""
    documented = {
        (s, t, c): (cat, rule) for s, t, c, _, _, cat, rule, _ in _inventory_rows()
    }
    in_code = {}
    for scope, name in ((SCOPE_PUBLIC, "public"), (SCOPE_ORG, "org_*")):
        for table, cols in rules_for_scope(scope).items():
            for col, spec in cols.items():
                in_code[(name, table, col)] = (spec.category, spec.text)
    assert documented, "no inventory rows parsed"
    assert in_code == documented
    assert {t for s, t, _ in documented if s == "public"} >= LEGACY_TABLES
