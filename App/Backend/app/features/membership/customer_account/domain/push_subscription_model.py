"""PushSubscription model — a browser's Web Push subscription for a CustomerAccount (HAP-27)."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Uuid

from app import Base, db


class PushSubscription(Base):
    """One browser/device's Web Push subscription, tied to a CustomerAccount.

    Stored once per browser endpoint rather than per WinningNumber: a single
    subscription (endpoint + keys) represents one browser instance and
    covers every ticket that account owns across every org, so HAP-28's
    send step resolves "who to notify" by joining CustomerAccount ->
    Customer.portal_account_id -> WinningNumber in each org, not by
    filtering subscriptions themselves.

    Attributes:
        id: Unique identifier (UUID).
        customer_account_id: FK to the owning CustomerAccount.
        endpoint: The push service URL (globally unique per browser subscription).
        p256dh: Base64url-encoded client public key, for payload encryption.
        auth: Base64url-encoded client auth secret, for payload encryption.
        user_agent: Optional browser user-agent string, for debugging/cleanup.
        created_at: Timestamp when the subscription was captured.
        consent_timestamp: When the account consented to push notifications
            (DSGVO-13-02/Art. 7 Abs. 1 DSGVO) — set once, at first-time
            subscribe, and never touched by a later re-subscribe (e.g. key
            rotation) for the same endpoint, since that isn't a fresh act
            of consent. Kept separate from created_at so the evidence of
            consent doesn't silently move if the row is ever touched for
            an unrelated reason.
    """

    __tablename__ = "push_subscription"

    id = db.Column(Uuid, primary_key=True, default=uuid.uuid4)
    customer_account_id = db.Column(
        Uuid,
        db.ForeignKey("customer_account.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    endpoint = db.Column(db.Text, nullable=False, unique=True)
    p256dh = db.Column(db.String(255), nullable=False)
    auth = db.Column(db.String(255), nullable=False)
    user_agent = db.Column(db.String(500), nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    consent_timestamp = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    def to_dict(self) -> dict[str, Any]:
        """Convert the subscription to a dictionary."""
        return {
            "id": str(self.id),
            "endpoint": self.endpoint,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "consent_timestamp": self.consent_timestamp.isoformat()
            if self.consent_timestamp
            else None,
        }

    def __repr__(self) -> str:
        """Return string representation of the subscription."""
        return f"<PushSubscription {self.endpoint[:40]}...>"
