"""Per-run anonymity proof (D16): k-anonymity with automatic generalization and a linkage test.

Quasi-identifiers (QI) per customer of one organization:

* PLZ region: leading digits of ``postal_code`` (2 after D4, 1 after
  generalization, ``None`` when suppressed),
* name-length class of first + last name,
* bucket of the number of winning numbers,
* preferred delivery method,
* latest winning-number year.

Generalized or suppressed values act as wildcards: a customer's anonymity set
is every customer of the org whose QIs are *compatible* with its own. Raw QI
signatures are only held in memory for the linkage test and never logged.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Connection

from app.core.anonymize import config
from app.core.shared.exceptions import ValidationError


@dataclass(frozen=True)
class QuasiId:
    """Quasi-identifier signature of one customer (no direct identifiers)."""

    plz: str | None
    name_len: str | None
    winning_numbers: str
    delivery: str | None
    year: int | None


Signature = tuple[QuasiId, datetime | None]


def _plz_region(value: str | None) -> str | None:
    if not value:
        return None
    digits = ""
    for char in value[: config.PLZ_KEEP_DIGITS]:
        if not char.isdigit():
            break
        digits += char
    return digits or None


def _name_class(first: str | None, last: str | None) -> str | None:
    total = len(first or "") + len(last or "")
    if not total:
        return None
    for limit in config.NAME_LENGTH_CLASSES:
        if total <= limit:
            return f"<={limit}"
    return f">{config.NAME_LENGTH_CLASSES[-1]}"


def _wn_bucket(count: int) -> str:
    top = config.WINNING_NUMBER_BUCKET_MAX
    return f"{top}+" if count >= top else str(count)


def collect_signatures(conn: Connection, schema: str) -> dict[object, Signature]:
    """Return ``{customer_pk: (QuasiId, created_at)}`` of one org schema."""
    rows = conn.execute(
        text(
            "SELECT c.id, c.postal_code, c.first_name, c.last_name, "  # nosec B608
            "c.preferred_delivery_method, c.created_at, count(w.id), max(w.year) "
            f'FROM "{schema}".customer c LEFT JOIN "{schema}".winning_number w '
            "ON w.customer_id = c.id GROUP BY c.id"
        )
    )
    return {
        pk: (
            QuasiId(
                _plz_region(plz),
                _name_class(first, last),
                _wn_bucket(count),
                delivery,
                year,
            ),
            created,
        )
        for pk, plz, first, last, delivery, created, count, year in rows
    }


def _plz_compatible(a: str | None, b: str | None) -> bool:
    return a is None or b is None or a.startswith(b) or b.startswith(a)


def compatible(a: QuasiId, b: QuasiId) -> bool:
    """True if ``b`` could be the same person as ``a`` judged by QIs alone."""
    return (
        _plz_compatible(a.plz, b.plz)
        and (a.name_len is None or b.name_len is None or a.name_len == b.name_len)
        and a.winning_numbers == b.winning_numbers
        and (a.delivery is None or b.delivery is None or a.delivery == b.delivery)
        and a.year == b.year
    )


def anonymity_sets(signatures: dict[object, Signature]) -> dict[object, int]:
    """Size of each customer's anonymity set (compatible customers incl. itself)."""
    items = [(pk, sig[0]) for pk, sig in signatures.items()]
    return {pk: sum(compatible(qi, other) for _, other in items) for pk, qi in items}


@dataclass
class KResult:
    """Metrics of the k-anonymity step (no values)."""

    k_min: int | None = None
    generalized: int = 0
    suppressed: int = 0


_LEVELS = (
    # (column, SQL expression, counts as)
    (
        "postal_code",
        "left(postal_code, 1) || repeat('X', length(postal_code) - 1)",
        "g",
    ),
    ("postal_code", "NULL", "s"),
    ("preferred_delivery_method", "NULL", "s"),
)


def enforce_k_anonymity(conn: Connection, schema: str, k: int) -> KResult:
    """Generalize/suppress QIs of customers below ``k``, then re-check.

    Raises:
        ValidationError: ``anonymize.k_anonymity_violated`` if any customer is
            still in an anonymity set smaller than ``k`` after all levels.
    """
    result = KResult()
    for column, expression, kind in (*_LEVELS, (None, None, None)):
        sets = anonymity_sets(collect_signatures(conn, schema))
        small = [pk for pk, size in sets.items() if size < k]
        result.k_min = min(sets.values()) if sets else None
        if not small:
            return result
        if column is None:
            break
        changed = conn.execute(
            text(
                f'UPDATE "{schema}".customer SET {column} = {expression} '  # nosec B608
                f"WHERE id IN :ids AND {column} IS NOT NULL"
            ).bindparams(bindparam("ids", expanding=True)),
            {"ids": small},
        ).rowcount
        if kind == "g":
            result.generalized += changed
        else:
            result.suppressed += changed
    raise ValidationError(
        f"k-anonymity below {k} in {schema} after generalization",
        error_code="anonymize.k_anonymity_violated",
    )
