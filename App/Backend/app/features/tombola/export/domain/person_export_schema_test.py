"""Guard: every column of an exported table is either exported or consciously excluded (AT-207)."""

import pytest

from app.features.tombola.export.domain.person_export_schema import (
    PERSON_EXPORT_TABLES,
    PersonExportTable,
)


@pytest.mark.parametrize(
    "spec", PERSON_EXPORT_TABLES, ids=lambda s: s.model.__tablename__
)
def test_every_model_column_has_an_export_decision(spec: PersonExportTable):
    """Fails when a migration adds a column without deciding export vs. exclusion."""
    model_columns = {c.key for c in spec.model.__table__.columns}
    decided = set(spec.exported) | set(spec.excluded)
    assert model_columns - decided == set(), "new column without GDPR export decision"
    assert decided - model_columns == set(), "stale export/exclusion entry"


@pytest.mark.parametrize(
    "spec", PERSON_EXPORT_TABLES, ids=lambda s: s.model.__tablename__
)
def test_no_column_is_both_exported_and_excluded(spec: PersonExportTable):
    assert set(spec.exported) & set(spec.excluded) == set()


@pytest.mark.parametrize(
    "spec", PERSON_EXPORT_TABLES, ids=lambda s: s.model.__tablename__
)
def test_exclusions_carry_a_reason(spec: PersonExportTable):
    assert all(reason.strip() for reason in spec.excluded.values())


def test_secret_columns_are_never_exported():
    forbidden = {
        "password_hash",
        "claim_secret_encrypted",
        "claim_secret_lookup_hash",
        "endpoint",
        "p256dh",
        "auth",
    }
    exported = {c for spec in PERSON_EXPORT_TABLES for c in spec.exported}
    assert exported & forbidden == set()
