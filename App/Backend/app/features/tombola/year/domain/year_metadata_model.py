"""Year Metadata model for managing year-specific tombola configuration.

Each year can have specific metadata that controls the tombola rules:
- highest_ticket_number: maximum valid winning number for this year
- max_double_winners: maximum number of distinct winning numbers that can win exactly 2 times
- max_triple_winners: maximum number of distinct winning numbers that can win exactly 3 times
"""

from datetime import UTC, datetime

from app import Base, db
from app.core.shared.utils.utc_iso import utc_iso


class YearMetadata(Base):
    """YearMetadata model representing configuration parameters for a specific year.

    Attributes:
        id: Unique identifier
        year: Integer year this metadata applies to (not a foreign key)
        highest_ticket_number: Maximum valid winning number for this year
        max_double_winners: Maximum count of distinct numbers that can win exactly 2 times
        max_triple_winners: Maximum count of distinct numbers that can win exactly 3 times
        created_at: Timestamp when the metadata was created
        updated_at: Timestamp when the metadata was last updated
    """

    __bind_key__ = "org"
    __tablename__ = "year_metadata"

    id = db.Column(db.Integer, primary_key=True)
    year = db.Column(db.Integer, nullable=False, unique=True)
    highest_ticket_number = db.Column(db.Integer, nullable=False)
    max_double_winners = db.Column(db.Integer, nullable=False, default=0)
    max_triple_winners = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    def __repr__(self):
        """Return string representation of YearMetadata."""
        return f"<YearMetadata year={self.year} highest_ticket={self.highest_ticket_number}>"

    def to_dict(self):
        """Convert YearMetadata to dictionary."""
        return {
            "id": self.id,
            "year": self.year,
            "highest_ticket_number": self.highest_ticket_number,
            "max_double_winners": self.max_double_winners,
            "max_triple_winners": self.max_triple_winners,
            "created_at": utc_iso(self.created_at),
            "updated_at": utc_iso(self.updated_at),
        }
