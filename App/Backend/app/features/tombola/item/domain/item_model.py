"""Item model for managing raffle prizes/items donated for the Adventskalender Tombola.

Items represent physical prizes that are donated and can be assigned to blocks
for organized raffle distribution. See ``item_block_assignment_model.py`` for
the assignment join model linking items to blocks.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, text
from sqlalchemy.orm import Mapped, relationship

from app import Base, db

if TYPE_CHECKING:
    from app.features.membership.donator.domain.models import Donator
    from app.features.tombola.item.domain.item_block_assignment_model import (
        ItemBlockAssignment,
    )


class Item(Base):
    """Item model representing a raffle prize in the Adventskalender Tombola.

    Attributes:
        id: Unique identifier
        name: Item name/description (required)
        quantity: Number of units available (required, min 1)
        donator_id: Foreign key to donator (required)
        raffle_start_day: First day of raffle period (1-24, required, default 1)
        raffle_end_day: Last day of raffle period (1-24, required, default 24)
        raffle_as_single_block: Draw all units together in one implicit block (default False)
        year: Year of the raffle (required)
        unit_price: Price per unit in EUR (required)
        notes: Additional notes about the item (optional)
        created_at: Timestamp when item was created
        updated_at: Timestamp when item was last updated
        donator: Relationship to Donator
        block_assignments: Relationship to ItemBlockAssignment entries
    """

    __bind_key__ = "org"
    __tablename__ = "items"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    quantity: Mapped[int] = db.Column(db.Integer, nullable=False, default=1)
    donator_id = db.Column(db.Integer, db.ForeignKey("donators.id"), nullable=False)
    raffle_start_day = db.Column(db.Integer, nullable=False, default=1)
    raffle_end_day = db.Column(db.Integer, nullable=False, default=24)
    raffle_as_single_block = db.Column(
        db.Boolean, nullable=False, default=False, server_default=text("false")
    )
    year = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    # Constraints
    __table_args__ = (
        CheckConstraint("quantity >= 1", name="check_quantity_positive"),
        CheckConstraint(
            "raffle_start_day >= 1 AND raffle_start_day <= 24",
            name="check_start_day_range",
        ),
        CheckConstraint(
            "raffle_end_day >= 1 AND raffle_end_day <= 24", name="check_end_day_range"
        ),
        CheckConstraint(
            "raffle_start_day <= raffle_end_day", name="check_raffle_period_valid"
        ),
        CheckConstraint("unit_price >= 0", name="check_unit_price_non_negative"),
    )

    # Relationships
    donator: Mapped["Donator"] = relationship("Donator", back_populates="items")
    block_assignments: Mapped[list["ItemBlockAssignment"]] = relationship(
        "ItemBlockAssignment", back_populates="item", cascade="all, delete-orphan"
    )

    def __repr__(self):
        """Return string representation of Item."""
        return f"<Item {self.name} (x{self.quantity})>"

    def to_dict(self, include_donator=False, include_blocks=False):
        """Convert item to dictionary.

        Args:
            include_donator: Whether to include donator details in the response
            include_blocks: Whether to include block assignments in the response

        Returns:
            Dictionary representation of the item
        """
        data = {
            "id": self.id,
            "name": self.name,
            "quantity": self.quantity,
            "donator_id": self.donator_id,
            "raffle_start_day": self.raffle_start_day,
            "raffle_end_day": self.raffle_end_day,
            "raffle_as_single_block": bool(self.raffle_as_single_block),
            "year": self.year,
            "unit_price": float(self.unit_price) if self.unit_price else 0.0,
            # Computed properties used by the API / frontend
            "total_price": self.total_price,
            "assigned_quantity": self.assigned_quantity,
            "available_quantity": self.available_quantity,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

        if include_donator and self.donator:
            data["donator"] = self.donator.to_dict()

        if include_blocks:
            data["block_assignments"] = [
                assignment.to_dict() for assignment in self.block_assignments
            ]

        return data

    @property
    def total_price(self) -> float:
        """Calculate total price (quantity * unit_price)."""
        return float(self.unit_price) * self.quantity if self.unit_price else 0.0

    @property
    def assigned_quantity(self) -> int:
        """Calculate total quantity assigned to blocks."""
        return sum(assignment.quantity for assignment in self.block_assignments)

    @property
    def available_quantity(self) -> int:
        """Calculate quantity not yet assigned to blocks."""
        return self.quantity - self.assigned_quantity
