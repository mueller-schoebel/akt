"""D16 per-org proof step and its run metrics (linkage test + k-anonymity)."""

from collections.abc import Sequence
from dataclasses import dataclass, field

from sqlalchemy.engine import Connection

from app.core.anonymize import config
from app.core.anonymize.anonymity_proof import (
    Signature,
    collect_signatures,
    compatible,
    enforce_k_anonymity,
)
from app.core.shared.exceptions import ValidationError


@dataclass
class ProofMetrics:
    """Metrics of one run's anonymity proof; never data values or offsets."""

    k_required: int = field(default_factory=lambda: config.K_ANONYMITY_MIN)
    k_min: int | None = None
    generalized_values: int = 0
    suppressed_values: int = 0
    linkage_checked_rows: int = 0
    linkage_unique_matches: int = 0
    linkage_rate: float = 0.0
    columns_processed: int = 0
    timestamp_columns_shifted: int = 0
    ids_remapped: int = 0


def linkage_unique_matches(
    raw: Sequence[Signature], anonymized: Sequence[Signature]
) -> int:
    """Count anonymized rows that match exactly one raw row on QIs + timestamp."""
    unique = 0
    for qi, created in anonymized:
        hits = sum(
            1 for rqi, rcreated in raw if rcreated == created and compatible(qi, rqi)
        )
        unique += hits == 1
    return unique


def prove_org(
    conn: Connection, schema: str, raw: list[Signature], metrics: ProofMetrics
) -> None:
    """D16 (b)+(c) for one org schema: k-anonymity, then the linkage test.

    Args:
        conn: Connection inside the schema's transaction.
        schema: Concrete ``org_<uuid>`` schema.
        raw: QI signatures collected before anonymization (memory only).
        metrics: Run metrics, updated in place.

    Raises:
        ValidationError: ``anonymize.k_anonymity_violated`` or
            ``anonymize.linkage_detected``.
    """
    k = enforce_k_anonymity(conn, schema, config.K_ANONYMITY_MIN)
    metrics.generalized_values += k.generalized
    metrics.suppressed_values += k.suppressed
    if k.k_min is not None:
        metrics.k_min = (
            k.k_min if metrics.k_min is None else min(metrics.k_min, k.k_min)
        )
    anonymized = list(collect_signatures(conn, schema).values())
    unique = linkage_unique_matches(raw, anonymized)
    metrics.linkage_checked_rows += len(anonymized)
    metrics.linkage_unique_matches += unique
    checked = metrics.linkage_checked_rows
    metrics.linkage_rate = metrics.linkage_unique_matches / checked if checked else 0.0
    if unique > config.LINKAGE_MAX_UNIQUE_MATCHES:
        raise ValidationError(
            f"{unique} anonymized customer(s) in {schema} link uniquely to raw rows",
            error_code="anonymize.linkage_detected",
        )
