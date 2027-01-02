"""Orchestrates an anonymization run: preflight, then one transaction per schema.

Per schema (one transaction): column rules (with the D16 leak check), D5
timestamp shift, for org schemas the D16 k-anonymity and linkage proof, then
the D3 id remap. Any violation rolls the schema back and fails the run.
"""

import re
from dataclasses import asdict, dataclass, field
from datetime import timedelta

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine

from app.core.anonymize import config
from app.core.anonymize.anonymity_check import ProofMetrics, prove_org
from app.core.anonymize.anonymity_proof import collect_signatures
from app.core.anonymize.id_remap import remap_schema_ids
from app.core.anonymize.org_exclusion import excluded_org_ids, remove_organizations
from app.core.anonymize.pseudonyms import Pseudonymizer
from app.core.anonymize.rule_spec import RuleKind
from app.core.anonymize.rules import (
    LEGACY_TABLES,
    rules_for_scope,
    scope_of_schema,
)
from app.core.anonymize.schema_audit import find_unclassified, list_schemas
from app.core.anonymize.table_anonymizer import SecretFactory, anonymize_table
from app.core.anonymize.timestamp_shift import (
    PUBLIC_OFFSET_KEY,
    offset_for,
    shift_table,
)
from app.core.anonymize.value_transform import ValueTransformer
from app.core.shared.exceptions import ValidationError

_UUID_PATTERN = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


@dataclass
class AnonymizeReport:
    """Row counts and proof metrics; never contains data values or offsets."""

    tables: dict[str, dict[str, int]] = field(default_factory=dict)
    removed_orgs: int = 0
    proof: ProofMetrics = field(default_factory=ProofMetrics)

    def as_dict(self) -> dict:
        """Return a JSON-serializable copy (metrics only)."""
        return asdict(self)


@dataclass
class _RunContext:
    transformer: ValueTransformer
    secrets: SecretFactory
    offsets: dict[str, timedelta]
    org_schemas: list[str]
    report: AnonymizeReport


def _preflight(conn: Connection) -> None:
    if config.TIMESTAMP_MODE not in {"keep", "truncate_day", "shift_per_org"}:
        raise ValidationError(
            "Invalid TIMESTAMP_MODE", error_code="anonymize.config_invalid"
        )
    if config.LEGACY_TABLE_POLICY not in {"abort_if_not_empty", "apply_rules"}:
        raise ValidationError(
            "Invalid LEGACY_TABLE_POLICY", error_code="anonymize.config_invalid"
        )
    missing = find_unclassified(conn)
    if missing:
        raise ValidationError(
            "Columns without anonymization rule: " + ", ".join(missing),
            error_code="anonymize.unclassified_columns",
        )
    if config.LEGACY_TABLE_POLICY == "abort_if_not_empty":
        for table in sorted(LEGACY_TABLES):
            if conn.execute(
                text(f'SELECT EXISTS (SELECT 1 FROM public."{table}")')  # nosec B608
            ).scalar():
                raise ValidationError(
                    f"Legacy table public.{table} is not empty",
                    error_code="anonymize.legacy_table_not_empty",
                )
    keys = [str(r[0]) for r in conn.execute(text("SELECT key FROM app_settings"))]
    if not all(_is_known_setting(k) for k in keys):
        raise ValidationError(
            "app_settings contains a key outside the allowlist",
            error_code="anonymize.app_setting_unknown",
        )


def _is_known_setting(key: str) -> bool:
    if key in config.APP_SETTINGS_ALLOWLIST:
        return True
    flag, _, org_id = key.partition(":")
    return flag in config.APP_SETTINGS_ORG_OVERRIDE_FLAGS and bool(_UUID_PATTERN.fullmatch(org_id))


def _set_state(engine: Engine, state: str) -> None:
    with engine.execution_options(isolation_level="AUTOCOMMIT").connect() as conn:
        name = conn.execute(text("SELECT current_database()")).scalar()
        conn.execute(text(f"COMMENT ON DATABASE \"{name}\" IS '{state}'"))


def _org_id_of(schema: str) -> str:
    raw = schema.removeprefix("org_")
    return f"{raw[:8]}-{raw[9:13]}-{raw[14:18]}-{raw[19:23]}-{raw[24:]}"


def _anonymize_schema(engine: Engine, schema: str, ctx: _RunContext) -> dict[str, int]:
    rules = rules_for_scope(scope_of_schema(schema))
    is_org = schema != "public"
    proof = ctx.report.proof
    counts = {}
    with engine.begin() as conn:
        existing: set[str] = set(
            conn.execute(
                text(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema = :s"
                ),
                {"s": schema},
            ).scalars()
        )
        present = [t for t in rules if t in existing]
        raw = list(collect_signatures(conn, schema).values()) if is_org else []
        for table in present:
            cols = rules[table]
            counts[table] = anonymize_table(
                conn, schema, table, cols, ctx.transformer, ctx.secrets
            )
            proof.columns_processed += sum(
                spec.rule.kind not in {RuleKind.KEEP, RuleKind.KEEP_PATH}
                for spec in cols.values()
            )
            if config.TIMESTAMP_MODE == "shift_per_org":
                proof.timestamp_columns_shifted += shift_table(
                    conn,
                    schema,
                    table,
                    ctx.offsets,
                    default_key=_org_id_of(schema) if is_org else PUBLIC_OFFSET_KEY,
                    org_column=None if is_org else config.PUBLIC_ORG_COLUMNS.get(table),
                    json_columns=tuple(
                        c for c, r in cols.items() if r.rule.kind is RuleKind.JSON_MAP
                    ),
                )
        if is_org:
            prove_org(conn, schema, raw, proof)
        if config.REMAP_TECHNICAL_IDS:
            tables = [t for t in present if t not in config.REMAP_EXCLUDED_TABLES]
            proof.ids_remapped += remap_schema_ids(
                conn, schema, tables, ctx.org_schemas
            )
    return counts


def run_anonymization(
    target_url: str, pseudo: Pseudonymizer, new_secrets: SecretFactory
) -> AnonymizeReport:
    """Anonymize every schema of the (already safety-checked) staging database.

    Order: preflight, remove excluded organizations, ``public``, then each
    ``org_<uuid>``; each schema in its own transaction. On failure the failing
    schema is rolled back and the database comment stays ``state=in-progress``:
    treat the database as tainted and restore it before another run.

    Args:
        target_url: Staging database URL (checked by ``assert_target_safe``).
        pseudo: Keyed derivation helper holding K.
        new_secrets: Fresh claim-secret producer for REGEN_SECRET columns.

    Returns:
        Row counts per schema/table plus the D16 proof metrics.

    Raises:
        ValidationError: Preflight failure, leak, k-anonymity or linkage
            violation (the failing schema is rolled back).
    """
    engine = create_engine(target_url, hide_parameters=True)
    report = AnonymizeReport()
    try:
        with engine.begin() as conn:
            _preflight(conn)
        _set_state(engine, config.STATE_IN_PROGRESS)
        with engine.begin() as conn:
            excluded = excluded_org_ids(conn)
            remove_organizations(conn, excluded)
            report.removed_orgs = len(excluded)
            schemas = list_schemas(conn)
            org_rows: list[object] = list(
                conn.execute(text("SELECT id FROM organizations")).scalars()
            )
            org_ids = [str(org_id) for org_id in org_rows]
        offsets = {
            key: offset_for(pseudo, key) for key in [PUBLIC_OFFSET_KEY, *org_ids]
        }
        ctx = _RunContext(
            ValueTransformer(pseudo),
            new_secrets,
            offsets,
            [s for s in schemas if s != "public"],
            report,
        )
        for schema in schemas:
            if schema != "public" and _org_id_of(schema) not in offsets:
                offsets[_org_id_of(schema)] = offset_for(pseudo, _org_id_of(schema))
            report.tables[schema] = _anonymize_schema(engine, schema, ctx)
        _set_state(engine, config.STATE_DONE)
    finally:
        engine.dispose()
    return report
