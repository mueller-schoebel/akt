"""UsageEvent model — self-hosted, aggregate-only product analytics (AT-154).

Lives in the shared schema (like ``Organization``/``AppSetting``), not any
org's own schema, since the Super-Admin dashboard reads across every
organization at once. Deliberately carries no personal data — no user id,
no customer/donor reference, nothing beyond ``event_type``/``org_id``/
``year`` — this is product analytics ("who uses which feature"), not
tombola-participant tracking.
"""

from datetime import UTC, datetime

from sqlalchemy import Uuid

from app import Base, db


class UsageEvent(Base):
    """A single, anonymous product-usage event.

    Attributes:
        id: Unique identifier.
        event_type: Dot-namespaced event name (e.g. ``"draw.started"``,
            ``"item.created"``, ``"donor.created"``, ``"customer.created"``,
            ``"auth.login"``, ``"export.created"``).
        org_id: The organization the event happened in.
        year: The tombola year the event relates to, if applicable
            (``None`` for year-independent events like login).
        created_at: When the event was recorded (UTC).
    """

    __tablename__ = "usage_events"

    id = db.Column(db.Integer, primary_key=True)
    event_type = db.Column(db.String(50), nullable=False, index=True)
    org_id = db.Column(
        Uuid, db.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    year = db.Column(db.Integer, nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC), index=True
    )
