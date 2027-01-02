"""ItemBlockAssignment model — the join table assigning items to blocks."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Mapped, relationship

from app import Base, db
from app.core.shared.utils.utc_iso import utc_iso

if TYPE_CHECKING:
    from app.features.tombola.item.domain.block_model import Block
    from app.features.tombola.item.domain.item_model import Item


class ItemBlockAssignment(Base):
    """ItemBlockAssignment model representing the assignment of items to blocks.

    An item can be assigned to multiple blocks with different quantities.
    The sum of assigned quantities must not exceed the item's total quantity.

    Attributes:
        id: Unique identifier
        item_id: Foreign key to item
        block_id: Foreign key to block
        quantity: Number of units assigned to this block (must be <= item.quantity)
        created_at: Timestamp when assignment was created
        item: Relationship to Item
        block: Relationship to Block
    """

    __bind_key__ = "org"
    __tablename__ = "item_block_assignments"

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id"), nullable=False)
    block_id = db.Column(db.Integer, db.ForeignKey("blocks.id"), nullable=False)
    quantity: Mapped[int] = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    # Constraints
    __table_args__ = (
        CheckConstraint("quantity >= 1", name="check_assignment_quantity_positive"),
    )

    # Relationships
    item: Mapped["Item"] = relationship("Item", back_populates="block_assignments")
    block: Mapped["Block"] = relationship("Block", back_populates="item_assignments")

    def __repr__(self):
        """Return string representation of ItemBlockAssignment."""
        return f"<ItemBlockAssignment item_id={self.item_id} block_id={self.block_id} qty={self.quantity}>"

    def to_dict(self, include_item=False, include_block=False):
        """Convert assignment to dictionary.

        Args:
            include_item: Whether to include item details in the response
            include_block: Whether to include block details in the response

        Returns:
            Dictionary representation of the assignment
        """
        data = {
            "id": self.id,
            "item_id": self.item_id,
            "block_id": self.block_id,
            "quantity": self.quantity,
            "created_at": utc_iso(self.created_at),
        }

        # Always include block name for display purposes
        if self.block:
            data["block_name"] = self.block.name

        if include_item and self.item:
            data["item"] = self.item.to_dict(include_donator=True)

        if include_block and self.block:
            data["block"] = self.block.to_dict()

        return data
