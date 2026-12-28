"""Seed many similar customers so k-anonymity and linkage can be tested (AT-260)."""

from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.engine import Engine

BASE_TS = datetime(2025, 11, 1, 9, 0, 0)


def seed_population(
    engine: Engine,
    org_schema: str,
    groups: list[tuple[str, int]],
    start_id: int = 100,
) -> list[int]:
    """Insert ``count`` customers per ``(postal_code, count)`` group.

    Every customer gets the same name length, delivery method and one winning
    number of 2025, so the postal code alone decides the quasi-identifier
    group. Creation times are one hour apart (unique per customer).

    Returns:
        The inserted customer ids.
    """
    ids = []
    with engine.begin() as conn:
        n = start_id
        for postal_code, count in groups:
            for _ in range(count):
                conn.execute(
                    text(
                        f"INSERT INTO {org_schema}.customer (id, first_name, last_name, "  # nosec B608
                        "postal_code, preferred_delivery_method, created_at, updated_at) "
                        "VALUES (:i, 'Anna', 'Muster', :p, 'Abholung', :t, :t)"
                    ),
                    {"i": n, "p": postal_code, "t": BASE_TS + timedelta(hours=n)},
                )
                conn.execute(
                    text(
                        f"INSERT INTO {org_schema}.winning_number (id, customer_id, number, "  # nosec B608
                        "year, created_at, claim_secret_encrypted, claim_secret_lookup_hash) "
                        "VALUES (:i, :i, :i, 2025, :t, :s, :h)"
                    ),
                    {
                        "i": n,
                        "s": f"s{n}",
                        "h": f"h{n}",
                        "t": BASE_TS + timedelta(hours=n, minutes=5),
                    },
                )
                ids.append(n)
                n += 1
    return ids
