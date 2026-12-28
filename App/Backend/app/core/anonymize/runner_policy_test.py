"""Run-level policies: legacy tables, excluded orgs, allowlist, completeness, config."""

import pytest
from sqlalchemy import text

from app.core.anonymize import config
from app.core.anonymize.leak_fixture import LEAK
from app.core.anonymize.pseudonyms import Pseudonymizer
from app.core.anonymize.runner import run_anonymization
from app.core.anonymize.staging_constants import ORG_ID, ORG_SCHEMA
from app.core.shared.exceptions import ValidationError


def go(engine):
    url = engine.url.render_as_string(hide_password=False)
    return run_anonymization(
        url,
        Pseudonymizer(b"policy-test-key-0123"),
        lambda: {"claim_secret_encrypted": "e", "claim_secret_lookup_hash": "h"},
    )


def code_of(engine) -> str:
    with pytest.raises(ValidationError) as exc:
        go(engine)
    return exc.value.error_code


def test_unclassified_column_aborts_before_any_change(staging_engine):
    with staging_engine.begin() as conn:
        conn.execute(
            text(f"ALTER TABLE {ORG_SCHEMA}.customer ADD COLUMN shoe_size text")
        )
        conn.execute(
            text(
                f"INSERT INTO {ORG_SCHEMA}.customer (first_name, last_name, created_at, updated_at) VALUES ('{LEAK}', 'x', now(), now())"
            )
        )
    assert code_of(staging_engine) == "anonymize.unclassified_columns"
    with staging_engine.connect() as conn:
        assert (
            conn.execute(text(f"SELECT first_name FROM {ORG_SCHEMA}.customer")).scalar()
            == LEAK
        )


def test_legacy_table_with_rows_aborts(staging_engine):
    with staging_engine.begin() as conn:
        conn.execute(text("INSERT INTO public.donators (name) VALUES ('old')"))
    assert code_of(staging_engine) == "anonymize.legacy_table_not_empty"


def test_legacy_table_is_anonymized_when_policy_says_so(staging_engine, monkeypatch):
    monkeypatch.setattr(config, "LEGACY_TABLE_POLICY", "apply_rules")
    with staging_engine.begin() as conn:
        conn.execute(
            text(
                f"INSERT INTO public.donators (name, email) VALUES ('{LEAK}', '{LEAK}@x.de')"
            )
        )
    go(staging_engine)
    with staging_engine.connect() as conn:
        assert LEAK not in str(
            conn.execute(text("SELECT name, email FROM public.donators")).all()
        )


def test_unknown_app_setting_aborts(staging_engine):
    with staging_engine.begin() as conn:
        conn.execute(
            text("INSERT INTO app_settings (key, value) VALUES ('smtp_password', 'x')")
        )
    assert code_of(staging_engine) == "anonymize.app_setting_unknown"


def test_soft_deleted_org_is_removed_unless_configured(staging_engine, monkeypatch):
    with staging_engine.begin() as conn:
        conn.execute(text("UPDATE organizations SET deleted_at = now()"))
    go(staging_engine)
    with staging_engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM organizations")).scalar() == 0
        schemas = conn.execute(
            text("SELECT nspname FROM pg_namespace WHERE nspname = :s"),
            {"s": ORG_SCHEMA},
        ).all()
        assert schemas == []


def test_soft_deleted_org_is_kept_when_mirrored(staging_engine, monkeypatch):
    monkeypatch.setattr(config, "MIRROR_SOFT_DELETED_ORGS", True)
    with staging_engine.begin() as conn:
        conn.execute(text("UPDATE organizations SET deleted_at = now()"))
    go(staging_engine)
    with staging_engine.connect() as conn:
        assert str(conn.execute(text("SELECT id FROM organizations")).scalar()) == str(
            ORG_ID
        )


def test_demo_org_can_be_excluded(staging_engine, monkeypatch):
    monkeypatch.setattr(config, "MIRROR_DEMO_ORGS", False)
    with staging_engine.begin() as conn:
        conn.execute(text("UPDATE organizations SET is_demo = true"))
    go(staging_engine)
    with staging_engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM organizations")).scalar() == 0


def test_timestamps_can_be_truncated(staging_engine, monkeypatch):
    monkeypatch.setattr(config, "TIMESTAMP_MODE", "truncate_day")
    with staging_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO usage_events (event_type, org_id, created_at) "
                f"VALUES ('x', '{ORG_ID}', '2026-03-04 05:06:07')"
            )
        )
    go(staging_engine)
    with staging_engine.connect() as conn:
        assert (
            str(conn.execute(text("SELECT created_at FROM usage_events")).scalar())
            == "2026-03-04 00:00:00"
        )
