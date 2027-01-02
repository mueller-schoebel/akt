"""Tests for utc_iso and for its use in every serialized timestamp."""

import ast
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import DateTime

from app import db
from app.core.shared.utils.utc_iso import utc_iso

APP_DIR = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        # Columns are read back without an offset and hold UTC.
        (datetime(2026, 12, 1, 23, 30), "2026-12-01T23:30:00+00:00"),
        # Before a flush the attribute still holds the aware default.
        (datetime(2026, 12, 1, 23, 30, 0, 5, tzinfo=UTC), "2026-12-01T23:30:00.000005+00:00"),
        (
            datetime(2026, 12, 2, 0, 30, tzinfo=timezone(timedelta(hours=1))),
            "2026-12-01T23:30:00+00:00",
        ),
    ],
)
def test_utc_iso(value, expected):
    """Every timestamp is written in UTC with an explicit offset."""
    assert utc_iso(value) == expected


def _timestamp_columns() -> set[str]:
    """Names of all DateTime columns; Date columns (calendar days) are not included."""
    return {
        column.name
        for metadata in db.metadatas.values()
        for table in metadata.tables.values()
        for column in table.columns
        if isinstance(column.type, DateTime)
    }


def _plain_isoformat_calls(source: str, columns: set[str]) -> list[int]:
    """Lines that call isoformat() on an expression reading one of the columns."""
    return [
        node.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "isoformat"
        and any(
            isinstance(part, ast.Attribute) and part.attr in columns
            for part in ast.walk(node.func.value)
        )
    ]


def test_scan_finds_timestamps_but_not_calendar_days(app):
    """The scan below reports timestamp columns only."""
    columns = _timestamp_columns()

    assert _plain_isoformat_calls("self.draw_at.isoformat()", columns) == [1]
    assert _plain_isoformat_calls("o.created_at.replace(tzinfo=UTC).isoformat()", columns) == [1]
    assert _plain_isoformat_calls("self.draw_date.isoformat()", columns) == []


def test_every_timestamp_column_is_serialized_with_utc_iso(app):
    """A plain isoformat() drops the offset, and browsers then read UTC as local time."""
    columns = _timestamp_columns()
    found = [
        f"{path.relative_to(APP_DIR)}:{line}"
        for path in sorted(APP_DIR.rglob("*.py"))
        if not path.name.endswith("_test.py")
        for line in _plain_isoformat_calls(path.read_text(encoding="utf-8"), columns)
    ]

    assert found == [], "use utc_iso() from app.core.shared.utils.utc_iso"
