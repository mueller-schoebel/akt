"""DeliveryMethod model definitions for managing year-specific delivery options."""

from datetime import UTC, datetime
from typing import cast

from app import Base, db
from app.core.config.constants import DEFAULT_DELIVERY_METHODS
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.utils.utc_iso import utc_iso


class DeliveryMethod(Base):
    """Model for storing custom delivery methods.

    Attributes:
        id: Primary key
        year: The tombola year this delivery method belongs to
        name: Name of the delivery method (e.g. "DHL", "Kurier", "Selbstabholung")
        is_default: Whether this is a default method (Versand, Abholung)
        created_at: Record creation timestamp
    """

    __bind_key__ = "org"
    __tablename__ = "delivery_methods"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    year = db.Column(
        db.Integer,
        nullable=False,
        index=True,
        comment="Tombola year this delivery method belongs to",
    )
    name = db.Column(
        db.String(100), nullable=False, comment="Name of the delivery method"
    )
    is_default = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        comment="Whether this is a default method",
    )
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        comment="Record creation timestamp",
    )

    # Unique constraint: name must be unique per year
    __table_args__ = (
        db.UniqueConstraint("year", "name", name="uq_delivery_method_year_name"),
    )

    def to_dict(self) -> dict:
        """Convert to dictionary representation."""
        return {
            "id": self.id,
            "year": self.year,
            "name": self.name,
            "is_default": self.is_default,
            "created_at": utc_iso(self.created_at),
        }

    def __repr__(self):
        """Return string representation of DeliveryMethod."""
        return f"<DeliveryMethod {self.name} (Year {self.year})>"

    @staticmethod
    def get_all_for_year(year: int) -> list["DeliveryMethod"]:
        """Get all delivery methods for a year, including defaults."""
        return cast(
            list["DeliveryMethod"],
            get_current_org_session()
            .query(DeliveryMethod)
            .filter_by(year=year)
            .order_by(
                DeliveryMethod.is_default.desc(),  # Defaults first
                DeliveryMethod.name,
            )
            .all(),
        )

    @staticmethod
    def names_for_year(session, year: int) -> list[str]:
        """Return the selectable method names for a year, without writing anything.

        Falls back to the default names when the org has no rows for `year`
        yet: the rows are otherwise only created lazily by the admin
        `GET /delivery-methods/<year>` endpoint (`ensure_defaults_exist`),
        which read-only customer-facing paths must not trigger.

        Args:
            session: The org-scoped session to query.
            year: The year the delivery methods are scoped to.

        Returns:
            Configured names (defaults first), or `DEFAULT_DELIVERY_METHODS`.
        """
        rows = (
            session.query(DeliveryMethod.name)
            .filter_by(year=year)
            .order_by(DeliveryMethod.is_default.desc(), DeliveryMethod.name)
            .all()
        )
        return [name for (name,) in rows] or list(DEFAULT_DELIVERY_METHODS)

    @staticmethod
    def ensure_defaults_exist(year: int):
        """Ensure default delivery methods exist for a year."""
        session = get_current_org_session()
        defaults = ["Versand", "Abholung"]
        for name in defaults:
            existing = (
                session.query(DeliveryMethod).filter_by(year=year, name=name).first()
            )
            if not existing:
                method = DeliveryMethod(year=year, name=name, is_default=True)
                session.add(method)
        session.commit()
