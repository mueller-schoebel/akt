"""WinningNumber model — a ticket number, optionally owned by a customer."""

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import UniqueConstraint
from sqlalchemy.orm import Mapped, relationship

from app import Base, db
from app.core.shared.utils.claim_secret_crypto import (
    decrypt_claim_secret,
    encrypt_claim_secret,
    hash_claim_secret,
)

if TYPE_CHECKING:
    from app.features.membership.customer.domain.models import Customer


class WinningNumber(Base):
    """WinningNumber model representing a ticket number owned by a customer.

    A customer can own multiple winning numbers per year.
    The same winning number can be reused in different years.

    Attributes:
        id: Unique identifier
        customer_id: Foreign key to customer. NULL for a "blank" ticket
            number bulk-generated for print (HAP-25) before any customer
            claims it via its `claim_secret`.
        number: The winning number (ticket number)
        year: The year this winning number was used
        claim_secret_encrypted: The claim_secret UUID, encrypted at rest
            (see `app.core.shared.utils.claim_secret_crypto`) — never
            stored in plaintext, so a DB dump alone can't hand out every
            unclaimed ticket's secret. Use the `claim_secret` property to
            read the plaintext (decrypted on access), never this column
            directly.
        claim_secret_lookup_hash: Deterministic, keyed hash of the
            plaintext claim_secret, used to look up a row by a
            caller-submitted secret — `claim_secret_encrypted` can't be
            used for that since Fernet ciphertext is randomized per call.
        created_at: Timestamp when winning number was created
        late_claimed_at: When the ticket was claimed in the portal although
            its year already had a draw (naive UTC, #85); NULL otherwise.
            Display only, no prize logic depends on it.
        customer: Relationship to Customer (None until claimed)
    """

    __bind_key__ = "org"
    __tablename__ = "winning_number"

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(
        db.Integer, db.ForeignKey("customer.id"), nullable=True, index=True
    )
    number = db.Column(db.Integer, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    claim_secret_encrypted = db.Column(db.Text, nullable=False)
    claim_secret_lookup_hash = db.Column(
        db.String(64), nullable=False, unique=True, index=True
    )
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    late_claimed_at = db.Column(db.DateTime, nullable=True)

    # Relationship to customer
    customer: Mapped["Customer | None"] = relationship(back_populates="winning_numbers")

    # Ensure a winning number can only be assigned to one customer per year
    __table_args__ = (
        UniqueConstraint("number", "year", name="uix_winning_number_year"),
    )

    def __init__(self, **kwargs):
        """Generate (or accept) a claim_secret and derive its stored columns.

        Args:
            **kwargs: Standard model fields. `claim_secret` may be passed
                explicitly (e.g. tests pinning a known value); otherwise a
                fresh UUID is generated. `claim_secret_encrypted`/
                `claim_secret_lookup_hash` are always derived here, never
                passed in directly.
        """
        secret = kwargs.pop("claim_secret", None) or str(uuid.uuid4())
        kwargs["claim_secret_encrypted"] = encrypt_claim_secret(secret)
        kwargs["claim_secret_lookup_hash"] = hash_claim_secret(secret)
        super().__init__(**kwargs)

    @property
    def claim_secret(self) -> str:
        """The plaintext claim_secret, decrypted on access.

        Returns:
            The UUID string originally generated (or passed) at creation.
        """
        return decrypt_claim_secret(self.claim_secret_encrypted)

    def __repr__(self):
        """Return string representation of WinningNumber."""
        return f"<WinningNumber {self.number} ({self.year})>"

    def to_dict(self, include_customer=False):
        """Convert winning number to dictionary.

        Args:
            include_customer: Whether to include customer information

        The plaintext `claim_secret` is deliberately left out: it lets its
        holder claim a blank ticket, and this dict backs read-level GETs.
        Endpoints that must hand it out (the write-gated ticket list/QR,
        the print-shop export) read `claim_secret` explicitly.

        Returns:
            Dictionary representation of the winning number
        """
        data = {
            "id": self.id,
            "customer_id": self.customer_id,
            "number": self.number,
            "year": self.year,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "late_claimed_at": self.late_claimed_at.replace(tzinfo=UTC).isoformat()
            if self.late_claimed_at
            else None,
        }

        if include_customer and self.customer:
            data["customer"] = self.customer.to_dict()

        return data
