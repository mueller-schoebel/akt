"""DrawResult model definitions for tombola draw statistics and outcomes."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy.orm import Mapped, object_session, relationship

from app import Base, db

if TYPE_CHECKING:
    from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment


class DrawResult(Base):
    """Model for storing draw/raffle results.

    A DrawResult represents the outcome of a single tombola draw for a specific year.
    Multiple draws can exist per year; a re-draw keeps the older ones as history and
    marks them as superseded (see ``draw_supersession``).
    Individual assignments are stored in the related DrawAssignment table.

    Attributes:
        id (int): Primary key
        year (int): The tombola year (indexed for fast queries)
        draw_at (datetime): Timestamp when the draw was executed
        total_items (int): Total number of items in this draw
        total_assigned (int): Number of successfully assigned items
        created_at (datetime): Record creation timestamp
        updated_at (datetime): Record last update timestamp
        superseded_at (datetime | None): When a newer draw of the year replaced
            this one (UTC, naive); None for the year's current draw
        single_day_donator_ids (list[int] | None): Donors whose prizes this
            draw put on one day (#47); None for draws from before the rule
        assignments: Relationship to DrawAssignment (individual prize assignments)
    """

    __bind_key__ = "org"
    __tablename__ = "draw_result"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    year = db.Column(
        db.Integer, nullable=False, index=True, comment="Tombola year for this draw"
    )
    draw_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        comment="Timestamp when draw was executed",
    )
    total_items = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        comment="Total number of items in this draw",
    )
    total_assigned = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        comment="Number of successfully assigned items",
    )
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        comment="Record creation timestamp",
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        comment="Record last update timestamp",
    )

    superseded_at = db.Column(
        db.DateTime,
        nullable=True,
        comment="When a newer draw of the year replaced this one; NULL = current",
    )

    single_day_donator_ids = db.Column(
        db.JSON(none_as_null=True),
        nullable=True,
        comment="Donors whose prizes were drawn on one day; NULL = not recorded",
    )

    # Relationships
    assignments: Mapped[list["DrawAssignment"]] = relationship(
        "DrawAssignment",
        back_populates="draw_result",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def __repr__(self) -> str:
        """String representation of DrawResult."""
        return f"<DrawResult(id={self.id}, year={self.year}, draw_at={self.draw_at})>"

    def to_dict(self, include_assignments: bool = False) -> dict:
        """Convert DrawResult to dictionary representation.

        Args:
            include_assignments: If True, include all assignments in the output

        Returns:
            dict: Dictionary containing all DrawResult fields in API format
        """
        # Get assignments for nested results
        from typing import Any, cast

        assignments_list = [a.to_dict() for a in cast(Any, self.assignments).all()]
        stats = self.get_statistics()

        # Build results object with nested structure for API compatibility
        results = {
            "year": self.year,
            "draw_at": self.draw_at.isoformat() if self.draw_at else None,
            "total_items": self.total_items,
            "total_assignments": self.total_assigned,
            "assignments": assignments_list,
            "statistics": {
                "items_assigned": self.total_assigned,
                "items_unassigned": self.total_items - self.total_assigned,
                "unique_winners": stats.get("winners_count", 0),
                "days_with_draws": len(stats.get("items_per_date", {})),
            },
        }

        return {
            "id": self.id,
            "year": self.year,
            "draw_at": self.draw_at.isoformat() if self.draw_at else None,
            "results": results,
            "superseded_at": self.superseded_at.isoformat()
            if self.superseded_at
            else None,
            "single_day_donators": self.single_day_donators(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def single_day_donators(self) -> list[dict] | None:
        """Id and name of each donor whose prizes were drawn on one day; None if not recorded."""
        from app.features.membership.donator.domain.models import Donator

        session = object_session(self)
        ids: list[int] | None = self.single_day_donator_ids
        if ids is None:
            return None
        if not ids or session is None:
            return []
        rows = session.query(Donator.id, Donator.name).filter(Donator.id.in_(ids))
        return [{"id": row.id, "name": row.name} for row in rows.order_by(Donator.id)]

    def get_statistics(self) -> dict:
        """Calculate statistics for this draw result.

        Returns:
            dict: Statistics including items_per_date, total_assigned, winners_count
        """
        from collections import defaultdict

        # Calculate items per date (YYYY-12-DD format)
        items_per_date: defaultdict[str, int] = defaultdict(int)
        unique_winners = set()

        from typing import Any, cast

        for assignment in cast(Any, self.assignments).all():
            date_str = (
                assignment.draw_date.isoformat() if assignment.draw_date else None
            )
            if date_str:
                items_per_date[date_str] += assignment.quantity
            if assignment.winning_number:
                unique_winners.add(assignment.winning_number)

        return {
            "items_per_date": dict(items_per_date),
            "total_assigned": self.total_assigned,
            "winners_count": len(unique_winners),
        }
