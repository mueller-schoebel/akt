"""D1/D3/D5/D16: ID remap, timestamp shift and the per-run anonymity proof."""

import itertools
import json

import pytest
from sqlalchemy import text

from app.core.anonymize import config
from app.core.anonymize.anonymity_check import linkage_unique_matches
from app.core.anonymize.anonymity_proof import QuasiId
from app.core.anonymize.leak_fixture import LEAK, TS, seed_leak_data
from app.core.anonymize.population_fixture import seed_population
from app.core.anonymize.pseudonyms import Pseudonymizer
from app.core.anonymize.runner import run_anonymization
from app.core.anonymize.staging_constants import ORG_ID, ORG_SCHEMA
from app.core.anonymize.timestamp_shift import offset_for
from app.core.shared.exceptions import ValidationError

KEY = b"anonymity-test-key-0123"
_COUNTER = itertools.count()


def run(engine, key=KEY):
    return run_anonymization(
        engine.url.render_as_string(hide_password=False),
        Pseudonymizer(key),
        lambda: {
            "claim_secret_encrypted": f"e{(n := next(_COUNTER))}",
            "claim_secret_lookup_hash": f"h{n}",
        },
    )


def q(engine, sql):
    with engine.connect() as conn:
        return conn.execute(text(sql)).all()


@pytest.fixture
def k1(monkeypatch):
    monkeypatch.setattr(config, "K_ANONYMITY_MIN", 1)


@pytest.fixture
def seeded(staging_engine):
    seed_leak_data(staging_engine, ORG_SCHEMA, str(ORG_ID))
    return staging_engine


# --- D3: technical ids ---------------------------------------------------------


def test_remap_keeps_fk_integrity_and_no_original_id_survives(seeded, k1):
    tables = (
        "customer",
        "winning_number",
        "donators",
        "items",
        "blocks",
        "draw_result",
        "draw_assignments",
    )
    before = {
        t: {r[0] for r in q(seeded, f"SELECT id FROM {ORG_SCHEMA}.{t}")} for t in tables
    }
    acc_before = q(seeded, "SELECT id FROM public.customer_account")[0][0]
    user_before = q(seeded, 'SELECT id FROM public."user"')[0][0]
    run(seeded)
    for t in tables:
        after = {r[0] for r in q(seeded, f"SELECT id FROM {ORG_SCHEMA}.{t}")}
        assert len(after) == len(before[t]) and not (after & before[t]), t
    # FKs inside the org schema still resolve
    assert (
        q(
            seeded,
            f"SELECT count(*) FROM {ORG_SCHEMA}.winning_number w "
            f"JOIN {ORG_SCHEMA}.customer c ON c.id = w.customer_id",
        )[0][0]
        == 1
    )
    assert (
        q(
            seeded,
            f"SELECT count(*) FROM {ORG_SCHEMA}.draw_assignments a "
            f"JOIN {ORG_SCHEMA}.items i ON i.id = a.item_id "
            f"JOIN {ORG_SCHEMA}.blocks b ON b.id = a.block_id "
            f"JOIN {ORG_SCHEMA}.draw_result r ON r.id = a.draw_result_id",
        )[0][0]
        == 1
    )
    # public UUIDs and the cross-schema reference move together
    acc_after = q(seeded, "SELECT id FROM public.customer_account")[0][0]
    assert acc_after != acc_before
    assert (
        q(seeded, f"SELECT portal_account_id FROM {ORG_SCHEMA}.customer")[0][0]
        == acc_after
    )
    assert (
        q(seeded, "SELECT customer_account_id FROM public.customer_account_org_link")[
            0
        ][0]
        == acc_after
    )
    assert q(seeded, 'SELECT id FROM public."user"')[0][0] != user_before
    assert (
        q(
            seeded,
            'SELECT count(*) FROM public.user_permissions p JOIN public."user" u '
            "ON u.id = p.user_id",
        )[0][0]
        == 1
    )
    # org ids/schemas are kept on purpose
    assert q(seeded, "SELECT id FROM public.organizations")[0][0] == ORG_ID
    # sequences continue after the new max id
    with seeded.begin() as conn:
        new_id = conn.execute(
            text(
                f"INSERT INTO {ORG_SCHEMA}.blocks (name, start_day, end_day, created_at, updated_at) "
                "VALUES ('n', 1, 2, now(), now()) RETURNING id"
            )
        ).scalar()
    assert new_id > max(
        r[0] for r in q(seeded, f"SELECT id FROM {ORG_SCHEMA}.blocks WHERE name <> 'n'")
    )


def test_remap_differs_between_runs(seeded, k1):
    run(seeded)
    first = q(seeded, f"SELECT id FROM {ORG_SCHEMA}.customer")[0][0]
    run(seeded)
    assert q(seeded, f"SELECT id FROM {ORG_SCHEMA}.customer")[0][0] != first


# --- D5: timestamps --------------------------------------------------------------


def test_offset_is_bounded_nonzero_and_key_dependent():
    a = offset_for(Pseudonymizer(KEY), str(ORG_ID))
    b = offset_for(Pseudonymizer(b"another-key-012345"), str(ORG_ID))
    limit = config.TIMESTAMP_SHIFT_MAX_DAYS * 86400
    assert 86400 <= abs(a.total_seconds()) <= limit
    assert a != b


def test_timestamps_shift_per_org_keeping_order_and_business_days(staging_engine, k1):
    seed_population(staging_engine, ORG_SCHEMA, [("12345", 3)])
    seed_leak_data(staging_engine, ORG_SCHEMA, str(ORG_ID))
    before = q(
        staging_engine,
        f"SELECT created_at FROM {ORG_SCHEMA}.customer ORDER BY created_at",
    )
    run(staging_engine)
    after = q(
        staging_engine,
        f"SELECT created_at FROM {ORG_SCHEMA}.customer ORDER BY created_at",
    )
    deltas = {a[0] - b[0] for a, b in zip(after, before, strict=True)}
    assert len(deltas) == 1 and deltas.pop() == offset_for(
        Pseudonymizer(KEY), str(ORG_ID)
    )
    assert q(
        staging_engine,
        f"SELECT draw_date::text, year FROM {ORG_SCHEMA}.draw_assignments a, "
        f"{ORG_SCHEMA}.draw_result r",
    )[0] == ("2026-12-01", 2026)
    assert q(
        staging_engine,
        f"SELECT raffle_start_day, raffle_end_day, year FROM {ORG_SCHEMA}.items",
    )[0] == (1, 24, 2026)
    assert q(staging_engine, 'SELECT created_at FROM public."user"')[0][
        0
    ] == TS + offset_for(Pseudonymizer(KEY), str(ORG_ID))
    pending = next(
        r[0]
        for r in q(
            staging_engine, f"SELECT pending_contact_change FROM {ORG_SCHEMA}.customer"
        )
        if r[0]
    )
    assert pending["requested_at"] != "2026-01-01"


# --- D16: k-anonymity, linkage, report ---------------------------------------------


def test_small_groups_are_generalized_until_k_holds(staging_engine):
    seed_population(
        staging_engine, ORG_SCHEMA, [("12345", 5), ("13000", 3), ("14999", 2)]
    )
    report = run(staging_engine)
    plz = sorted(
        r[0]
        for r in q(staging_engine, f"SELECT postal_code FROM {ORG_SCHEMA}.customer")
    )
    assert sum(p.startswith("12") for p in plz) == 5
    assert [p for p in plz if p.startswith("1X")] == ["1XXXX"] * 5
    assert report.proof.k_min >= config.K_ANONYMITY_MIN
    assert report.proof.generalized_values == 5
    assert report.proof.suppressed_values == 0


def test_suppression_then_failure_when_k_cannot_be_reached(staging_engine):
    seed_population(staging_engine, ORG_SCHEMA, [("12345", 5), ("98765", 2)])
    report = run(staging_engine)
    assert report.proof.suppressed_values >= 2
    with staging_engine.begin() as conn:
        conn.execute(text(f"DELETE FROM {ORG_SCHEMA}.winning_number"))
        conn.execute(text(f"DELETE FROM {ORG_SCHEMA}.customer"))
    seed_population(staging_engine, ORG_SCHEMA, [("12345", 3)])
    with pytest.raises(ValidationError) as exc:
        run(staging_engine)
    assert exc.value.error_code == "anonymize.k_anonymity_violated"
    assert (
        q(
            staging_engine,
            f"SELECT count(*) FROM {ORG_SCHEMA}.customer WHERE first_name = 'Anna'",
        )[0][0]
        == 3
    )  # rolled back


def test_linkage_counts_unique_matches():
    qi = QuasiId("12", "<=12", "1", "Abholung", 2025)
    raw = [(qi, TS), (qi, TS.replace(hour=1))]
    assert linkage_unique_matches(raw, [(qi, TS)]) == 1
    assert (
        linkage_unique_matches(
            raw, [(QuasiId("1", "<=12", "1", "Abholung", 2025), TS.replace(hour=9))]
        )
        == 0
    )


def test_linkage_with_unshifted_timestamps_aborts(staging_engine, monkeypatch):
    monkeypatch.setattr(config, "TIMESTAMP_MODE", "keep")
    seed_population(staging_engine, ORG_SCHEMA, [("12345", 5)])
    with pytest.raises(ValidationError) as exc:
        run(staging_engine)
    assert exc.value.error_code == "anonymize.linkage_detected"


def test_shifted_run_has_no_linkage_and_report_holds_no_values(
    staging_engine, tmp_path
):
    seed_population(staging_engine, ORG_SCHEMA, [("12345", 6)])
    report = run(staging_engine)
    assert report.proof.linkage_unique_matches == 0
    assert report.proof.columns_processed > 0
    dumped = json.dumps(report.as_dict())
    for forbidden in (
        "12345",
        "Anna",
        "Muster",
        LEAK,
        str(ORG_ID),
        "Abholung",
        "2025-11",
    ):
        assert forbidden not in dumped
