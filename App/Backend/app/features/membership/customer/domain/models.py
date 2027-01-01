"""Customer model for managing buyers and their winning numbers.

A customer can have multiple winning numbers across different years.
"""

from datetime import UTC, datetime

from sqlalchemy import Uuid
from sqlalchemy.orm import Mapped, relationship

from app import Base, db
from app.features.membership.customer.domain.winning_number_model import (
    WinningNumber,
)

__all__ = ["Customer", "WinningNumber"]

DATA_ORIGIN_ORGANIZER = "organizer"
DATA_ORIGIN_CUSTOMER = "customer"


def _origin_of_new_customer(context) -> str:
    """Who creates this customer: only the customer app inserts one with a login."""
    linked = context.get_current_parameters().get("portal_account_id") is not None
    return DATA_ORIGIN_CUSTOMER if linked else DATA_ORIGIN_ORGANIZER


class Customer(Base):
    """Customer model representing a buyer in the Adventskalender Tombola.

    Attributes:
        id: Unique identifier
        first_name: Customer's first name (required)
        last_name: Customer's last name (required)
        email: Customer's email address (optional)
        phone: Customer's phone number (optional)
        street: Street and house number (optional)
        city: City name (optional)
        postal_code: Postal/ZIP code (optional)
        notes: Additional notes about the customer (optional)
        created_at: Timestamp when customer was created
        updated_at: Timestamp when customer was last updated
        portal_account_id: UUID of the linked CustomerAccount (HAP-22 Account
            Mode), or NULL if this customer never linked a PWA login. Not a
            DB-level ForeignKey: CustomerAccount lives on the default bind's
            shared schema while Customer lives in each org's own schema —
            SQLAlchemy's schema_translate_map (see app/core/shared/db/org_engine.py)
            would rewrite a same-string FK target into this org's schema,
            which has no customer_account table. The link's *validity*
            (does this UUID identify a real CustomerAccount) is enforced at
            the application layer (CustomerAccountService); the *one
            Customer per account per org* invariant is still DB-enforced
            via the unique index below.
        pending_contact_change: Unresolved self-service name/address change
            submitted via the Customer PWA's Konto screen, awaiting org-admin
            accept/reject (see ContactSelfServiceService). NULL means there
            is no unresolved request. Independent of any DrawAssignment's
            own pending_change_request.
        preferred_delivery_method: The account's default delivery method in
            this org (HAP-44), chosen at claim time or on the Konto screen.
            Applied to newly drawn assignments and to this customer's
            still-"offen" ones; NULL means the column default ("Versand").
        data_origin: Who created this customer (#176): "organizer", or
            "customer" for one created through the Customer PWA. NULL means
            unknown (records from before the column existed). Set once on
            insert; later changes by either side leave it as it is.
        winning_numbers: Relationship to WinningNumber entries
    """

    __bind_key__ = "org"
    __tablename__ = "customer"

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    street = db.Column(db.String(200), nullable=True)
    city = db.Column(db.String(100), nullable=True)
    postal_code = db.Column(db.String(20), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    portal_account_id = db.Column(Uuid, nullable=True, unique=True, index=True)
    pending_contact_change = db.Column(db.JSON, nullable=True)
    preferred_delivery_method = db.Column(db.String(100), nullable=True)
    data_origin = db.Column(
        db.String(20),
        nullable=True,
        default=_origin_of_new_customer,
        comment="Who created the customer: 'organizer' or 'customer'; NULL = unknown",
    )
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    # Relationship to winning numbers
    winning_numbers: Mapped[list["WinningNumber"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )

    def __repr__(self):
        """Return string representation of customer."""
        return f"<Customer {self.first_name} {self.last_name}>"

    def to_dict(self, include_winning_numbers=False, year=None):
        """Convert customer to dictionary.

        Args:
            include_winning_numbers: Whether to include winning numbers in the response
            year: Filter winning numbers by year (optional)

        Returns:
            Dictionary representation of the customer
        """
        data = {
            "id": self.id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "email": self.email,
            "phone": self.phone,
            "street": self.street,
            "city": self.city,
            "postal_code": self.postal_code,
            "notes": self.notes,
            "pending_contact_change": self.pending_contact_change,
            "preferred_delivery_method": self.preferred_delivery_method,
            "data_origin": self.data_origin,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

        if include_winning_numbers:
            winning_numbers = self.winning_numbers
            if year is not None:
                # Filter winning numbers by year
                winning_numbers = [wn for wn in winning_numbers if wn.year == year]
            data["winning_numbers"] = [wn.to_dict() for wn in winning_numbers]

        return data

    @property
    def full_name(self) -> str:
        """Return full name of the customer."""
        return f"{self.first_name} {self.last_name}"
