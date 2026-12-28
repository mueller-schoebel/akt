"""Per-org demo calendar-clock override model."""

from datetime import UTC, datetime

from sqlalchemy import text

from app import Base, db


class DemoCalendarOverride(Base):
    """Single-row-per-org override of "today" for the public Advent calendar.

    ``simulated_date IS NULL`` means "no override, use the real date" — the
    normal state for every non-demo org, and the reset state a demo visitor
    returns to after a presentation.

    Attributes:
        id: Unique identifier.
        simulated_date: The date `CalendarClock` should treat as "today" for
            this org, or `None` to use the real date.
        updated_at: Timestamp when the override was last changed.
    """

    __bind_key__ = "org"
    __tablename__ = "demo_calendar_override"

    id = db.Column(db.Integer, primary_key=True)
    simulated_date = db.Column(db.Date, nullable=True)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        server_default=text("now()"),
    )
