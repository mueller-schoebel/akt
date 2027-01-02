"""API model field for stored timestamps."""

from datetime import datetime
from typing import Any

from flask_restx import fields

from app.core.shared.utils.utc_iso import utc_iso


class UtcTimestamp(fields.Raw):
    """Write a DateTime column in UTC with an explicit offset.

    For responses marshalled from a model object, which skip ``to_dict()``.
    Text is passed through, so marshalling a result twice is safe.
    """

    __schema_type__ = "string"
    __schema_format__ = "date-time"

    def format(self, value: Any) -> Any:
        """Return a datetime as ISO 8601 with offset, anything else unchanged."""
        return utc_iso(value) if isinstance(value, datetime) else value
