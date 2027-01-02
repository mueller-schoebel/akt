---
name: datetime-timezone-best-practices
description: Documents the correct cross-Python-version pattern for UTC timestamps (`datetime.now(timezone.utc)`) and common naive/aware datetime pitfalls. Use when writing or reviewing backend code that handles timestamps or timezones.
---

# Skill: DateTime and Timezone Best Practices

**When to use:** Working with timestamps, UTC conversions, timezone-aware datetime objects.

**Status:** Documented from Ticket 101 (DateTime Compatibility Refactoring)

## Problem

Inconsistent datetime handling across Python versions and libraries can cause:

- 🐛 **Runtime errors** ("datetime.datetime has no attribute 'UTC'")
- 📅 **Timezone bugs** (Mixing naive and aware datetimes)
- 🔄 **Migration issues** (Code that worked in Python 3.10 breaks in 3.12)

## Solution Pattern

### 1. Use `timezone.utc` for UTC timestamps

**Python 3.11+ compatible:**

```python
from datetime import datetime, timezone

# ✅ CORRECT
timestamp = datetime.now(timezone.utc)

# ❌ WRONG (Python 3.13 removed datetime.UTC alias)
timestamp = datetime.now(datetime.UTC)

# ❌ WRONG (deprecated)
timestamp = datetime.utcnow()
```

### 2. Import pattern

Always import both `datetime` and `timezone`:

```python
# ✅ CORRECT
from datetime import datetime, timezone

# Then use it:
item.updated_at = datetime.now(timezone.utc)

# ❌ WRONG
from datetime import datetime
item.updated_at = datetime.now(datetime.UTC)  # AttributeError on Python 3.12+
```

### 3. Database defaults (SQLAlchemy)

For model timestamp columns:

```python
from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Item(db.Model):
    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
```

Or use Flask-SQLAlchemy's built-in:

```python
# Alternative: Use utcnow function reference
created_at = db.Column(db.DateTime, default=datetime.utcnow)
```

### 4. Serialization

`DateTime` columns hold UTC but are read back without an offset, and browsers read such a text as local time. Write every timestamp with `utc_iso()`; `utc_iso_test.py` fails on a plain `isoformat()`:

```python
from app.core.shared.utils.utc_iso import utc_iso

"created_at": utc_iso(self.created_at),       # 2026-12-01T10:00:00+00:00, None stays None
"draw_date": self.draw_date.isoformat(),      # Date column: a calendar day, no offset
```

If a route marshals a model object directly (without `to_dict()`), declare the field as `UtcTimestamp` from `app.core.shared.utils.utc_timestamp_field`.

### 5. Linting considerations

Ruff may suggest `datetime.UTC` as a "modern" approach, but it's not available in all Python versions we support:

```python
# If ruff warns about timezone.utc, suppress with:
timestamp = datetime.now(timezone.utc)  # noqa: UP017
```

This suppresses the "UP017: Use `datetime.UTC` alias" warning for Python 3.13+ compatibility.

## Compatibility Matrix

| Python | `datetime.UTC` | `timezone.utc` | `datetime.utcnow()` |
| ------ | -------------- | -------------- | ------------------- |
| 3.10   | ❌             | ✅             | ✅ (deprecated)     |
| 3.11   | ✅             | ✅             | ✅ (deprecated)     |
| 3.12   | ✅             | ✅             | ✅ (deprecated)     |
| 3.13   | ❌             | ✅             | ❌ (removed)        |

**Recommendation:** Use `timezone.utc` for maximum compatibility.

## Common Datetime Mistakes

### ❌ Naive timestamps (no timezone info)

```python
# BAD: This loses timezone info
created_at = datetime.now()  # Naive datetime

# GOOD: Explicitly UTC-aware
created_at = datetime.now(timezone.utc)
```

### ❌ Comparing naive and aware datetimes

```python
# BAD: Can raise TypeError
if datetime.now() > db.session.query(Item).first().created_at:
    ...

# GOOD: Both aware
if datetime.now(timezone.utc) > db.session.query(Item).first().created_at:
    ...
```

### ❌ Storing local time instead of UTC

```python
# BAD: Local time, breaks in different timezones
from datetime import datetime
created_at = datetime.now()

# GOOD: Store in UTC always
from datetime import datetime, timezone
created_at = datetime.now(timezone.utc)
```

## Testing Datetime Code

When testing code with timestamps:

```python
from datetime import datetime, timezone
from unittest import mock

def test_item_updated_at():
    mock_now = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)

    with mock.patch('app.features.tombola.item.domain.item_service.datetime') as mock_datetime:
        mock_datetime.now.return_value = mock_now

        item = ItemService.update_item(item_id=1, ...)

        assert item.updated_at == mock_now
```

## Related Documentation

- [Backend Quality Checks](../../../Docs/documentation/ops/security/security-practices/code-quality/backend-quality.md)
- [Python datetime docs](https://docs.python.org/3/library/datetime.html)
- [PEP 495 – Local Time Disambiguation](https://www.python.org/dev/peps/pep-0495/)
