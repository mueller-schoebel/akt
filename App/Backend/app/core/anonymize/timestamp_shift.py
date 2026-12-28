"""D5: shift all timestamps of one organization by a per-run random offset.

The offset is derived from the run's pseudonym key K (``offset_for``), so it
is never stored or logged and differs between runs under the per-run key
policy (D2). Within one organization every timestamp moves by the same offset:
order and intervals stay intact. DATE columns move by the whole-day part.
Business day/year fields (``year``, ``raffle_*_day``, ``start_day``/``end_day``)
are integers and therefore never touched; date columns that carry tombola
calendar semantics are listed in ``config.TIMESTAMP_SHIFT_EXCLUDED``.
"""

import json
from datetime import date, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.anonymize import config
from app.core.anonymize.pseudonyms import Pseudonymizer

PUBLIC_OFFSET_KEY = "public"
_DAY = 86400


def offset_for(pseudo: Pseudonymizer, org_key: str) -> timedelta:
    """Return the offset of one organization (|offset| in [1 day, N days])."""
    span = config.TIMESTAMP_SHIFT_MAX_DAYS * _DAY - _DAY
    number = int.from_bytes(pseudo.digest("ts-offset", org_key)[:8], "big")
    magnitude = _DAY + number % (span + 1)
    sign = -1 if (number >> 63) & 1 else 1
    return timedelta(seconds=sign * magnitude)


def _time_columns(conn: Connection, schema: str, table: str) -> list[tuple[str, str]]:
    rows = conn.execute(
        text(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = :s AND table_name = :t "
            "AND (data_type LIKE 'timestamp%' OR data_type = 'date')"
        ),
        {"s": schema, "t": table},
    )
    return [
        (col, kind)
        for col, kind in rows
        if (table, col) not in config.TIMESTAMP_SHIFT_EXCLUDED
    ]


def _shift_json_value(value: object, offset: timedelta) -> object:
    if not isinstance(value, str):
        return value
    try:
        if len(value) == 10:  # plain ISO date
            return (date.fromisoformat(value) + timedelta(days=offset.days)).isoformat()
        return (datetime.fromisoformat(value) + offset).isoformat()
    except ValueError:
        return value


def _shift_json(
    conn: Connection, schema: str, table: str, col: str, where: str, params: dict
) -> None:
    offset: timedelta = params["off"]
    rows = conn.execute(
        text(
            f'SELECT id, "{col}" FROM "{schema}"."{table}" AS t '  # nosec B608
            f'WHERE "{col}" IS NOT NULL AND {where}'
        ),
        params,
    ).all()
    for pk, value in rows:
        if not isinstance(value, dict):
            continue
        new = {
            k: _shift_json_value(v, offset) if k in config.TIMESTAMP_JSON_KEYS else v
            for k, v in value.items()
        }
        if new != value:
            conn.execute(
                text(
                    f'UPDATE "{schema}"."{table}" SET "{col}" = CAST(:v AS json) '  # nosec B608
                    "WHERE id = :pk"
                ),
                {"v": json.dumps(new), "pk": pk},
            )


def shift_table(
    conn: Connection,
    schema: str,
    table: str,
    offsets: dict[str, timedelta],
    *,
    default_key: str,
    org_column: str | None = None,
    json_columns: tuple[str, ...] = (),
) -> int:
    """Shift every non-excluded date/time column (and JSON timestamp keys) of a table.

    Args:
        conn: Connection inside the schema's transaction.
        schema: Concrete schema.
        table: Table name.
        offsets: Offset per org key (org id or ``PUBLIC_OFFSET_KEY``).
        default_key: Offset key for rows without an organization column/value.
        org_column: Column naming the row's organization (public tables).
        json_columns: JSON columns whose ``TIMESTAMP_JSON_KEYS`` are shifted.

    Returns:
        Number of columns shifted.
    """
    cols = _time_columns(conn, schema, table)
    if not cols and not json_columns:
        return 0
    groups: list[tuple[str, dict]] = []
    if org_column:
        for key, off in offsets.items():
            if key != PUBLIC_OFFSET_KEY:
                groups.append((f't."{org_column}"::text = :o', {"o": key, "off": off}))
        groups.append((f't."{org_column}" IS NULL', {"off": offsets[default_key]}))
    else:
        groups.append(("TRUE", {"off": offsets[default_key]}))
    for where, params in groups:
        sets = [
            f'"{c}" = t."{c}" + :days' if kind == "date" else f'"{c}" = t."{c}" + :off'
            for c, kind in cols
        ]
        if sets:
            conn.execute(
                text(
                    f'UPDATE "{schema}"."{table}" AS t SET {", ".join(sets)} '  # nosec B608
                    f"WHERE {where}"
                ),
                {**params, "days": params["off"].days},
            )
        for col in json_columns:
            _shift_json(conn, schema, table, col, where, params)
    return len(cols) + len(json_columns)
