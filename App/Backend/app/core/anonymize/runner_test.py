"""Safeguards (1) and (3): PII columns change, LEAK values appear nowhere afterwards."""

import pytest
from sqlalchemy import text

from app.core.anonymize import config
from app.core.anonymize.leak_fixture import LEAK, seed_leak_data
from app.core.anonymize.pseudonyms import Pseudonymizer
from app.core.anonymize.rule_spec import RuleKind
from app.core.anonymize.rules import (
    LEGACY_TABLES,
    SCOPE_ORG,
    SCOPE_PUBLIC,
    rules_for_scope,
)
from app.core.anonymize.runner import run_anonymization
from app.core.anonymize.staging_constants import ORG_ID, ORG_SCHEMA
from app.core.shared.exceptions import ValidationError

PASSIVE = {RuleKind.KEEP, RuleKind.KEEP_PATH}


def fake_secrets():
    return {
        "claim_secret_encrypted": "regen-enc",
        "claim_secret_lookup_hash": "regen-hash",
    }


def anonymize(url):
    return run_anonymization(url, Pseudonymizer(b"runner-test-key-0123"), fake_secrets)


def pii_columns():
    """Yield (schema, table, column, rule) for every column that must change."""
    for scope, schema in ((SCOPE_PUBLIC, "public"), (SCOPE_ORG, ORG_SCHEMA)):
        for table, cols in rules_for_scope(scope).items():
            for col, spec in cols.items():
                if spec.rule.kind not in PASSIVE:
                    yield schema, table, col, spec.rule.kind


def snapshot(engine):
    out = {}
    with engine.connect() as conn:
        for schema, table, col, _ in pii_columns():
            sql = f'SELECT "{col}"::text FROM {schema}."{table}" WHERE "{col}" IS NOT NULL'
            out[(schema, table, col)] = set(conn.execute(text(sql)).scalars())
    return out


@pytest.fixture(autouse=True)
def _single_row_fixture_k(monkeypatch):
    """The leak fixture holds one customer; k-anonymity is proven in anonymity_test."""
    from app.core.anonymize import config as anon_config

    monkeypatch.setattr(anon_config, "K_ANONYMITY_MIN", 1)


@pytest.fixture
def seeded(staging_engine):
    seed_leak_data(staging_engine, ORG_SCHEMA, str(ORG_ID))
    return staging_engine


def test_fixture_covers_every_pii_column(seeded):
    """New PII column without fixture data would make safeguard (1) vacuous."""
    for (schema, table, col), values in snapshot(seeded).items():
        if schema == "public" and table in LEGACY_TABLES:
            continue  # legacy tables are empty by policy, see runner_policy_test
        kind = next(
            k for s, t, c, k in pii_columns() if (s, t, c) == (schema, table, col)
        )
        if kind is RuleKind.DELETE_ROWS:
            with seeded.connect() as conn:
                count = conn.execute(
                    text(f'SELECT count(*) FROM {schema}."{table}"')
                ).scalar()
            assert count, f"fixture has no rows for {schema}.{table}"
        else:
            assert values, f"fixture has no data for {(schema, table, col)}"


def test_pii_columns_no_longer_contain_original_values(seeded):
    """Safeguard (1): a column marked as PII must not keep its original values."""
    before = snapshot(seeded)
    anonymize(seeded.url.render_as_string(hide_password=False))
    after = snapshot(seeded)
    for key, originals in before.items():
        assert not (originals & after[key]), f"original value survived in {key}"


def test_leak_values_appear_nowhere(seeded):
    """Safeguard (3): scan every column of every table (JSON included) for LEAK."""
    anonymize(seeded.url.render_as_string(hide_password=False))
    with seeded.connect() as conn:
        tables = conn.execute(
            text(
                "SELECT table_schema, table_name, column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' OR table_schema LIKE 'org\\_%'"
            )
        ).all()
        for schema, table, col in tables:
            hits = conn.execute(
                text(
                    f'SELECT count(*) FROM {schema}."{table}" WHERE "{col}"::text LIKE :p'
                ),
                {"p": f"%{LEAK}%"},
            ).scalar()
            assert hits == 0, f"LEAK value in {schema}.{table}.{col}"


def test_deleted_tables_are_empty_and_secrets_regenerated(seeded):
    anonymize(seeded.url.render_as_string(hide_password=False))
    with seeded.connect() as conn:
        for table in ("super_admin", "token_blacklist", "push_subscription"):
            assert (
                conn.execute(text(f"SELECT count(*) FROM public.{table}")).scalar() == 0
            )
        assert (
            conn.execute(
                text(f"SELECT claim_secret_encrypted FROM {ORG_SCHEMA}.winning_number")
            ).scalar()
            == "regen-enc"
        )
        hash_ = conn.execute(text('SELECT password_hash FROM public."user"')).scalar()
        assert hash_ == config.UNUSABLE_PASSWORD_HASH


def test_relationships_survive_and_json_is_mapped(seeded):
    anonymize(seeded.url.render_as_string(hide_password=False))
    with seeded.connect() as conn:
        assert (
            conn.execute(
                text(
                    f"SELECT count(*) FROM {ORG_SCHEMA}.winning_number w "
                    f"JOIN {ORG_SCHEMA}.customer c ON c.id = w.customer_id"
                )
            ).scalar()
            == 1
        )
        pending = conn.execute(
            text(f"SELECT pending_contact_change FROM {ORG_SCHEMA}.customer")
        ).scalar()
        assert set(pending) == {"first_name", "street", "requested_at"}


def test_rerun_is_repeatable(seeded):
    url = seeded.url.render_as_string(hide_password=False)
    anonymize(url)
    anonymize(url)
    with seeded.connect() as conn:
        assert (
            conn.execute(text(f"SELECT count(*) FROM {ORG_SCHEMA}.customer")).scalar()
            == 1
        )
        comment = conn.execute(
            text(
                "SELECT shobj_description(oid,'pg_database') FROM pg_database "
                "WHERE datname = current_database()"
            )
        ).scalar()
        assert comment == config.STATE_DONE


def test_failure_rolls_back_schema_and_stays_in_progress(seeded, monkeypatch):
    from app.core.anonymize.value_transform import ValueTransformer

    original = ValueTransformer.transform

    def boom(self, rule, value, table, column):
        if table == "donators":
            raise ValidationError("boom", error_code="anonymize.test")
        return original(self, rule, value, table, column)

    monkeypatch.setattr(ValueTransformer, "transform", boom)
    with pytest.raises(ValidationError):
        anonymize(seeded.url.render_as_string(hide_password=False))
    with seeded.connect() as conn:
        assert (
            conn.execute(text(f"SELECT first_name FROM {ORG_SCHEMA}.customer"))
            .scalar()
            .startswith(LEAK)
        )
        assert (
            LEAK not in conn.execute(text('SELECT email FROM public."user"')).scalar()
        )
        comment = conn.execute(
            text(
                "SELECT shobj_description(oid,'pg_database') FROM pg_database "
                "WHERE datname = current_database()"
            )
        ).scalar()
        assert comment == config.STATE_IN_PROGRESS
