"""Serialization of stored timestamps for API responses and exports."""

from datetime import UTC, datetime


def utc_iso(value: datetime | None) -> str | None:
    """Return a stored timestamp as ISO 8601 in UTC with an explicit offset.

    DateTime columns hold UTC and are read back without tzinfo. Without an
    offset, JavaScript's ``new Date(...)`` reads the text as local time. Only
    for points in time: calendar days (Date columns) have no offset.

    Args:
        value: A naive UTC value, an aware value, or None.

    Returns:
        The timestamp ending in ``+00:00``, or None.
    """
    if value is None:
        return None
    aware = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return aware.isoformat()
