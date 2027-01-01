"""DrawAssignment model for storing individual prize assignments.

Each assignment represents one or more units of an item being assigned
to a winning number on a specific day.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import ColumnElement, func, literal_column
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, relationship

from app import Base, db

if TYPE_CHECKING:
    from app.features.tombola.draw.domain.draw_model import DrawResult
    from app.features.tombola.item.domain.block_model import Block
    from app.features.tombola.item.domain.item_model import Item


class DrawAssignment(Base):
    """Model for storing individual draw assignments.

    Each record represents an assignment of item units to a winning number
    on a specific day. Multiple assignments can belong to the same draw result.

    Attributes:
        id: Primary key
        draw_result_id: Foreign key to DrawResult
        item_id: Foreign key to Item
        draw_date: Full date in format YYYY-12-DD (e.g. 2024-12-01)
        winning_number: The winning number (can be NULL if no winners available)
        block_id: Foreign key to Block (optional, if part of a block)
        quantity: Number of item units assigned (default 1)
        created_at: Record creation timestamp
        draw_result: Relationship to DrawResult
        item: Relationship to Item
        block: Relationship to Block (optional)
    """

    __bind_key__ = "org"
    __tablename__ = "draw_assignments"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    draw_result_id = db.Column(
        db.Integer,
        db.ForeignKey("draw_result.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Foreign key to draw result",
    )
    item_id = db.Column(
        db.Integer,
        db.ForeignKey("items.id"),
        nullable=False,
        index=True,
        comment="Foreign key to item",
    )
    draw_date = db.Column(
        db.Date,
        nullable=False,
        index=True,
        comment="Draw date in format YYYY-12-DD (e.g. 2024-12-01)",
    )
    winning_number = db.Column(
        db.Integer,
        nullable=True,
        index=True,
        comment="The winning number (NULL if no winners available)",
    )
    block_id = db.Column(
        db.Integer,
        db.ForeignKey("blocks.id"),
        nullable=True,
        comment="Foreign key to block if part of a block",
    )
    quantity = db.Column(
        db.Integer, nullable=False, default=1, comment="Number of item units assigned"
    )
    notes = db.Column(
        db.Text,
        nullable=True,
        comment="Notes about this assignment (e.g. special instructions)",
    )
    status = db.Column(
        db.String(20),
        nullable=False,
        default="offen",
        comment="Assignment status: offen, verteilt, problem",
    )
    delivery_method = db.Column(
        db.String(100),
        nullable=False,
        default="Versand",
        comment="Delivery method: Versand, Abholung, or custom value",
    )
    pending_change_request = db.Column(
        db.JSON,
        nullable=True,
        comment=(
            "Customer-submitted delivery method/address change awaiting "
            "organizer accept/reject (HAP-23/HAP-24), once status is no "
            "longer 'offen'. NULL when there is no unresolved request. "
            "Shape: {delivery_method?, street?, city?, postal_code?, "
            "requested_at}."
        ),
    )
    address_snapshot = db.Column(
        db.JSON,
        nullable=True,
        comment=(
            "Shipping address (street/city/postal_code) frozen the first "
            "time status moves away from 'offen' (HAP-24), so a later "
            "change to Customer's address can't silently affect an "
            "assignment already being processed. NULL until that first "
            "transition; updated only via an accepted pending_change_request."
        ),
    )
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        comment="Record creation timestamp",
    )

    # Relationships
    draw_result: Mapped["DrawResult"] = relationship(
        "DrawResult", back_populates="assignments"
    )
    item: Mapped["Item"] = relationship("Item")
    block: Mapped["Block | None"] = relationship("Block")

    # Constraints
    __table_args__ = (
        db.CheckConstraint("quantity >= 1", name="check_quantity_positive"),
    )

    @hybrid_property
    def has_winner(self) -> bool:
        """Whether the units have a winning number; NULL and 0 (no number left) mean none."""
        return bool(self.winning_number)

    @has_winner.inplace.expression
    @classmethod
    def _has_winner_expression(cls) -> ColumnElement[bool]:
        """SQL version of ``has_winner``; never NULL, so it can be negated."""
        zero: ColumnElement[int] = literal_column("0")  # no bind, so GROUP BY matches SELECT
        return func.coalesce(cls.winning_number, zero) != zero

    def __repr__(self):
        """Return string representation of DrawAssignment."""
        return f"<DrawAssignment(id={self.id}, item_id={self.item_id}, draw_date={self.draw_date}, winning_number={self.winning_number})>"

    def to_dict(self):
        """Convert assignment to dictionary.

        Returns:
            Dictionary representation of the assignment.
        """
        from app.features.tombola.draw.domain.draw_assignment_display import (
            resolve_customer_and_address,
        )

        # Extract day from draw_date (YYYY-12-DD -> DD as integer)
        day = self.draw_date.day if self.draw_date else None
        customer_id, customer_name, customer_address = resolve_customer_and_address(self)

        return {
            "id": self.id,
            "day": day,
            "winning_number": self.winning_number,
            "customer_id": customer_id,
            "customer_name": customer_name,
            "customer_address": customer_address,
            "item_id": self.item_id,
            "item_name": self.item.name if self.item else None,
            "item_value": float(self.item.unit_price)
            if self.item and self.item.unit_price
            else None,
            "block_id": self.block_id,
            "block_name": self.block.name if self.block else None,
            "notes": self.notes,
            "status": self.status,
            "delivery_method": self.delivery_method,
            "pending_change_request": self.pending_change_request,
            "address_snapshot": self.address_snapshot,
        }
