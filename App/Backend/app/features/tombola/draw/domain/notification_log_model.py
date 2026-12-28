"""NotificationLog model — marks one calendar day as already push-notified per type (HAP-28, HAP-43)."""

from datetime import UTC, datetime

from app import Base, db

NOTIFICATION_TYPE_WIN = "win"
NOTIFICATION_TYPE_DOOR_OPEN = "door_open"


class NotificationLog(Base):
    """Records that one notification type for one org/day has already been sent.

    The background trigger job runs on a short interval and must stay
    idempotent per day — without this, every tick would re-notify every
    subscriber for the same day. Claimed per type so the "you won" and
    "new door open" sends can't block each other.

    Attributes:
        id: Primary key.
        notified_date: The calendar day (real or `CalendarClock`-simulated)
            notifications were sent for.
        notification_type: Which notification was sent
            (`NOTIFICATION_TYPE_WIN` or `NOTIFICATION_TYPE_DOOR_OPEN`).
            Unique together with `notified_date` — one row per
            day per type per org (this table lives on the org bind).
        created_at: Timestamp when the day was marked processed.
    """

    __bind_key__ = "org"
    __tablename__ = "notification_log"
    __table_args__ = (
        db.UniqueConstraint(
            "notified_date", "notification_type", name="uq_notification_log_date_type"
        ),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    notified_date = db.Column(db.Date, nullable=False)
    notification_type = db.Column(
        db.String(20), nullable=False, default=NOTIFICATION_TYPE_WIN
    )
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    def __repr__(self):
        """Return string representation of the log row."""
        return f"<NotificationLog {self.notified_date} {self.notification_type}>"
