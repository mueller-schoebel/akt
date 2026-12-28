"""Tests for scripts/check_db_indexes.py (AT-318).

Pure logic (gap rules, baseline ratchet) runs without a database. The reflection
test runs against a real PostgreSQL when DATABASE_URL points at one (the
migration-checks job does) and is skipped otherwise.
"""

import importlib.util
import os
import pathlib
import uuid

import pytest
from sqlalchemy import create_engine, text

_spec = importlib.util.spec_from_file_location(
    "cdi", pathlib.Path(__file__).with_name("check_db_indexes.py")
)
cdi = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cdi)


def table(columns, fks=(), covering=()):
    return cdi.TableModel(
        columns=frozenset(columns), foreign_keys=tuple(fks), covering=tuple(covering)
    )


def gap_targets(tables):
    return sorted((f.table, f.target) for f in cdi.find_gaps("default", tables))


def finding(table_name, target, branch="default"):
    return cdi.Finding(branch, table_name, target)


# --- gap rules -------------------------------------------------------------------


def test_foreign_key_without_index_is_a_gap():
    tables = {
        "pot": table({"id", "species_id"}, fks=[("species_id",)], covering=[("id",)])
    }
    assert gap_targets(tables) == [("pot", "fk(species_id)")]


def test_foreign_key_covered_by_leading_column_of_an_index():
    tables = {
        "pot": table(
            {"id", "species_id"},
            fks=[("species_id",)],
            covering=[("id",), ("species_id", "id")],
        )
    }
    assert gap_targets(tables) == []


def test_composite_foreign_key_is_checked_as_a_whole_in_any_order():
    fk = [("account_id", "zone_id")]
    cols = {"account_id", "zone_id", "id"}
    assert gap_targets({"spot": table(cols, fk, [("zone_id", "account_id")])}) == []
    assert gap_targets({"spot": table(cols, fk, [("account_id",)])}) == [
        ("spot", "fk(account_id, zone_id)")
    ]
    # A trailing column of a wider key does not cover the foreign key columns.
    assert gap_targets(
        {"spot": table(cols, fk, [("account_id", "id", "zone_id")])}
    ) == [("spot", "fk(account_id, zone_id)")]


def test_scope_column_must_lead_a_covering_key():
    trailing = {
        "thing": table({"id", "organization_id"}, covering=[("id", "organization_id")])
    }
    assert gap_targets(trailing) == [("thing", "organization_id")]
    leading = {
        "thing": table({"id", "organization_id"}, covering=[("organization_id", "id")])
    }
    assert gap_targets(leading) == []


def test_primary_key_and_unique_constraint_cover_as_well():
    pk = {
        "thing": table({"organization_id", "id"}, covering=[("organization_id", "id")])
    }
    assert gap_targets(pk) == []
    unique = {"thing": table({"year", "name"}, covering=[("year", "name")])}
    assert gap_targets(unique) == []


def test_year_and_year_id_are_scope_columns():
    tables = {"item": table({"year", "year_id"}, covering=[("id",)])}
    assert gap_targets(tables) == [("item", "year"), ("item", "year_id")]


def test_other_columns_are_not_scope_columns():
    tables = {"link": table({"customer_account_id", "name"}, covering=[("id",)])}
    assert gap_targets(tables) == []


def test_scope_column_that_is_a_single_column_foreign_key_is_reported_once():
    tables = {
        "user": table(
            {"id", "organization_id"}, fks=[("organization_id",)], covering=[("id",)]
        )
    }
    assert gap_targets(tables) == [("user", "fk(organization_id)")]
    covered = {
        "user": table(
            {"id", "organization_id"},
            fks=[("organization_id",)],
            covering=[("organization_id",)],
        )
    }
    assert gap_targets(covered) == []


def test_scope_column_in_a_composite_foreign_key_is_still_checked_on_its_own():
    fk = [("organization_id", "user_id")]
    tables = {
        "member": table({"organization_id", "user_id"}, fks=fk, covering=[("user_id",)])
    }
    assert gap_targets(tables) == [
        ("member", "fk(organization_id, user_id)"),
        ("member", "organization_id"),
    ]


def test_leading_columns_stop_at_an_expression():
    assert cdi.leading_columns(["a", "b", None, "c"]) == ("a", "b")
    assert cdi.leading_columns([None, "a"]) == ()


def test_org_schema_names_match_only_org_uuid_schemas():
    names = [
        "public",
        "org_1f4540df_a6bd_42a9_b760_613ada493583",
        "org_b09569e7_b9a7_41a9_b3c5_584007050517",
        "org_backup",
        "org_1f4540df_a6bd_42a9_b760_613ada493583_old",
        "information_schema",
    ]
    assert cdi.org_schema_names(names) == [
        "org_1f4540df_a6bd_42a9_b760_613ada493583",
        "org_b09569e7_b9a7_41a9_b3c5_584007050517",
    ]


# --- baseline document and ratchet ------------------------------------------------


def test_document_round_trips_and_lists_both_branches():
    findings = {
        finding("items", "year"),
        finding("items", "fk(donator_id)"),
        finding("x", "year", "org"),
    }
    doc = cdi.to_document(findings)
    assert doc == {
        "default": {"items": ["fk(donator_id)", "year"]},
        "org": {"x": ["year"]},
    }
    assert cdi.parse_baseline(doc) == findings


def test_parse_rejects_unknown_branch_and_bad_targets():
    with pytest.raises(cdi.GateError):
        cdi.parse_baseline({"public": {}})
    with pytest.raises(cdi.GateError):
        cdi.parse_baseline({"default": {"items": "year"}})
    with pytest.raises(cdi.GateError):
        cdi.parse_baseline({"default": {"items": [1]}})


def test_new_gap_fails_and_is_not_baselined():
    errors = cdi.compare({finding("items", "year")}, set(), None)
    assert len(errors) == 1 and errors[0].startswith("NEW gap default.items: year")


def test_stale_entry_fails_until_removed():
    errors = cdi.compare(set(), {finding("items", "year")}, None)
    assert len(errors) == 1 and errors[0].startswith(
        "STALE baseline entry default.items"
    )


def test_exact_match_passes():
    gaps = {finding("items", "year")}
    assert cdi.compare(gaps, set(gaps), set(gaps)) == []


def test_baseline_entry_missing_on_the_base_ref_fails():
    gaps = {finding("items", "year")}
    errors = cdi.compare(gaps, set(gaps), set())
    assert len(errors) == 1 and "not in the base ref's baseline" in errors[0]


def test_base_ref_without_a_baseline_file_allows_any_entry():
    gaps = {finding("items", "year")}
    assert cdi.compare(gaps, set(gaps), None) == []


def test_write_creates_baseline_when_missing(tmp_path):
    path = tmp_path / "db-index-baseline.json"
    kept = cdi.write_baseline({finding("items", "year")}, path)
    assert kept == {finding("items", "year")}
    assert cdi.load_baseline(path) == {finding("items", "year")}


def test_write_only_shrinks_an_existing_baseline(tmp_path):
    path = tmp_path / "db-index-baseline.json"
    path.write_text('{"default": {"items": ["year", "fk(donator_id)"]}, "org": {}}')
    gaps = {
        finding("items", "year"),
        finding("usage_events", "year"),
    }  # one fixed, one new
    kept = cdi.write_baseline(gaps, path)
    assert kept == {finding("items", "year")}
    assert cdi.load_baseline(path) == {finding("items", "year")}


def test_load_baseline_missing_file_is_none(tmp_path):
    assert cdi.load_baseline(tmp_path / "absent.json") is None


# --- reflection against a real PostgreSQL ------------------------------------------


@pytest.fixture
def pg_engine():
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith("postgresql"):
        pytest.skip("DATABASE_URL is not a PostgreSQL URL")
    engine = create_engine(url)
    yield engine
    engine.dispose()


def test_reflection_against_postgres(pg_engine):
    schema = f"db_index_gate_{uuid.uuid4().hex[:8]}"
    ddl = f"""
        create table {schema}.parent (
            id integer primary key,
            organization_id uuid,
            year integer
        );
        create table {schema}.child_ok (
            id integer primary key,
            parent_id integer references {schema}.parent (id)
        );
        create index child_ok_parent on {schema}.child_ok (parent_id);
        create table {schema}.child_partial (
            id integer primary key,
            parent_id integer references {schema}.parent (id)
        );
        create index child_partial_parent on {schema}.child_partial (parent_id) where id > 0;
        create table {schema}.child_expr (
            id integer primary key,
            parent_id integer references {schema}.parent (id)
        );
        create index child_expr_parent on {schema}.child_expr ((parent_id + 0));
        create table {schema}.child_unique (
            id integer primary key,
            parent_id integer references {schema}.parent (id),
            tag text,
            unique (parent_id, tag)
        );
        create table {schema}.scoped (
            id integer primary key,
            organization_id uuid not null,
            year integer not null
        );
        create index scoped_org_year on {schema}.scoped (organization_id, year);
    """
    try:
        with pg_engine.begin() as conn:
            conn.execute(text(f"create schema {schema}"))
            conn.exec_driver_sql(ddl)
        tables = cdi.reflect_tables(pg_engine, schema)
        gaps = sorted((f.table, f.target) for f in cdi.find_gaps("default", tables))
        assert gaps == [
            ("child_expr", "fk(parent_id)"),
            ("child_partial", "fk(parent_id)"),
            ("parent", "organization_id"),
            ("parent", "year"),
            ("scoped", "year"),
        ]
    finally:
        with pg_engine.begin() as conn:
            conn.execute(text(f"drop schema if exists {schema} cascade"))
