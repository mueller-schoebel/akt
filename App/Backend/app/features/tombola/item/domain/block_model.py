"""Block model for grouping items that should be raffled together.

Blocks allow organizing multiple items to be raffled on the same day,
preventing sponsors with many small donations from appearing on multiple days.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy.orm import Mapped, relationship

from app import Base, db

if TYPE_CHECKING:
    from app.features.tombola.item.domain.item_block_assignment_model import (
        ItemBlockAssignment,
    )


class Block(Base):
    """Block model representing a grouping of items for raffle.

    Items can be assigned to blocks with a specific quantity,
    ensuring they are raffled together on the same day.

    Attributes:
        id: Unique identifier.
        name: Block name/identifier (e.g., "Mediamarkt Block", "Block 1").
        notes: Additional notes about the block (optional).
        created_at: Timestamp when block was created.
        updated_at: Timestamp when block was last updated.
        item_assignments: Relationship to ItemBlockAssignment entries.
    """

    __bind_key__ = "org"
    __tablename__ = "blocks"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    notes = db.Column(db.Text, nullable=True)
    start_day = db.Column(db.Integer, nullable=False, server_default="1", default=1)
    end_day = db.Column(db.Integer, nullable=False, server_default="24", default=24)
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
        db.CheckConstraint(
            "start_day >= 1 AND start_day <= 24",
            name="check_block_start_day_range",
        ),
        db.CheckConstraint(
            "end_day >= 1 AND end_day <= 24", name="check_block_end_day_range"
        ),
        db.CheckConstraint(
            "start_day <= end_day", name="check_block_raffle_period_valid"
        ),
    )

    # Relationship to item assignments
    item_assignments: Mapped[list["ItemBlockAssignment"]] = relationship(
        "ItemBlockAssignment", back_populates="block", cascade="all, delete-orphan"
    )

    def __repr__(self):
        """Return string representation of block."""
        return f"<Block {self.name}>"

    def to_dict(self, include_items=False):
        """Convert block to dictionary.

        Args:
            include_items: Whether to include assigned items in the response.

        Returns:
            Dictionary representation of the block.
        """
        data = {
            "id": self.id,
            "name": self.name,
            "notes": self.notes,
            "start_day": self.start_day,
            "end_day": self.end_day,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

        if include_items:
            data["item_assignments"] = [
                assignment.to_dict(include_item=True)
                for assignment in self.item_assignments
            ]

        return data
