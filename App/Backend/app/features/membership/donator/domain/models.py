"""Donator model definitions for managing tombola donors."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import text
from sqlalchemy.orm import Mapped, relationship

from app import Base, db

if TYPE_CHECKING:
    from app.features.tombola.item.domain.item_model import Item


class Donator(Base):
    """Donator model for managing prize donors.

    Attributes:
        id: Unique identifier.
        name: Donor's business or person name.
        street: Street address (optional).
        house_number: House number (optional).
        city: City (optional).
        postal_code: Postal code (optional).
        phone: Phone number (optional).
        email: Email address (optional).
        notes: Notes about the donator (optional).
        website_url: Donator's website URL (optional).
        logo_path: Relative filesystem path to the donator's uploaded logo,
            under the uploads root (optional, never exposed directly —
            see `to_dict`'s `has_logo`).
        raffle_items_on_single_day: Draw all units of all items of this
            donator on one day per year (default False).
        created_at: Timestamp when created.
        updated_at: Timestamp when last updated.
    """

    __bind_key__ = "org"
    __tablename__ = "donators"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    street = db.Column(db.String(100), nullable=True)
    house_number = db.Column(db.String(20), nullable=True)
    city = db.Column(db.String(100), nullable=True)
    postal_code = db.Column(db.String(10), nullable=True)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    notes = db.Column(db.Text, nullable=True)
    website_url = db.Column(db.String(255), nullable=True)
    logo_path = db.Column(db.String(255), nullable=True)
    raffle_items_on_single_day = db.Column(
        db.Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(UTC))
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    # Relationship to items
    items: Mapped[list["Item"]] = relationship(back_populates="donator", lazy="dynamic")

    def to_dict(self) -> dict[str, Any]:
        """Convert donator to dictionary.

        Returns:
            Dictionary representation of the donator.
        """
        return {
            "id": self.id,
            "name": self.name,
            "street": self.street,
            "house_number": self.house_number,
            "city": self.city,
            "postal_code": self.postal_code,
            "phone": self.phone,
            "email": self.email,
            "notes": self.notes,
            "website_url": self.website_url,
            "has_logo": self.logo_path is not None,
            "raffle_items_on_single_day": bool(self.raffle_items_on_single_day),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    @property
    def has_logo(self) -> bool:
        """Return whether this donator has an uploaded logo.

        Backs the `has_logo` field flask-restx's `marshal_with` reads
        directly off the model when serializing responses from the logo
        routes (`logo_routes.py`), same value as `to_dict()`'s `has_logo`.
        """
        return self.logo_path is not None
