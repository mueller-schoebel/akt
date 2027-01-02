"""CustomerAccount model — a global, organization-independent PWA login."""

import uuid
from datetime import UTC, datetime
from typing import Any

import bcrypt
from sqlalchemy import Uuid

from app import Base, db
from app.core.shared.db.token_version_mixin import TokenVersionMixin
from app.core.shared.utils.user_validation import exceeds_bcrypt_limit
from app.core.shared.utils.utc_iso import utc_iso


class CustomerAccount(TokenVersionMixin, Base):
    """Global customer PWA account, spanning multiple organizations.

    Unlike ``Customer`` (per-org bookkeeping, no login), a ``CustomerAccount``
    is the single login a buyer uses across every org's Advent calendar they
    participate in (HAP-22, Account Mode). It lives on the default/shared
    bind, like ``User``/``SuperAdmin`` — never in an org's own schema.

    Attributes:
        id: Unique identifier (UUID).
        email: Login email (globally unique).
        password_hash: Bcrypt password hash.
        first_name: Optional first name.
        last_name: Optional last name.
        notify_on_win: Whether the account receives the "you won" Web Push
            notification (HAP-43). Defaults to ``True`` — it's the
            notification a customer enabling push expects to get.
        notify_on_door_open: Whether the account receives the daily "a new
            door is open" Web Push notification (HAP-43). Defaults to
            ``False`` (opt-in): up to 24 pushes per season is far more than
            a customer implicitly agreed to by enabling win notifications.
        created_at: Timestamp when the account was created.
        updated_at: Timestamp when the account was last updated.
    """

    __tablename__ = "customer_account"

    id = db.Column(Uuid, primary_key=True, default=uuid.uuid4)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(100), nullable=True)
    last_name = db.Column(db.String(100), nullable=True)
    notify_on_win = db.Column(db.Boolean, nullable=False, default=True)
    notify_on_door_open = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    def set_password(self, password: str) -> None:
        """Hash and set the account's password."""
        if not password or len(password) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if exceeds_bcrypt_limit(password):
            raise ValueError("Password must not exceed 72 bytes")
        password_bytes = password.encode("utf-8")
        salt = bcrypt.gensalt()
        hashed = bcrypt.hashpw(password_bytes, salt)
        self.password_hash = hashed.decode("utf-8")
        self._revoke_sessions_on_password_change()

    def check_password(self, password: str) -> bool:
        """Verify the account's password (over 72 bytes never matches; bcrypt would raise)."""
        if exceeds_bcrypt_limit(password):
            return False
        password_bytes = password.encode("utf-8")
        password_hash_bytes = self.password_hash.encode("utf-8")
        return bcrypt.checkpw(password_bytes, password_hash_bytes)

    def to_dict(self) -> dict[str, Any]:
        """Convert the account to a dictionary (excludes password hash)."""
        return {
            "id": str(self.id),
            "email": self.email,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "notify_on_win": self.notify_on_win,
            "notify_on_door_open": self.notify_on_door_open,
            "created_at": utc_iso(self.created_at),
        }

    def __repr__(self) -> str:
        """Return string representation of the account."""
        return f"<CustomerAccount {self.email}>"


class CustomerAccountOrgLink(Base):
    """Global index of which organizations a CustomerAccount has claimed a prize in (HAP-45).

    There is no other global index of "which orgs is this account linked
    to" — a ``Customer.portal_account_id`` link only exists inside each
    org's own schema, so without this table, listing an account's prizes
    across every org it participates in would require scanning every org's
    schema. This table is populated at claim time
    (``WinningNumberClaimService.claim_winning_number``) and read by the
    cross-org "my prizes" endpoint
    (``PortalAssignmentService.list_my_assignments_across_orgs``) to know
    which orgs to query.

    Lives on the default/shared bind, like ``CustomerAccount`` itself and
    ``Organization`` — never in a per-org schema.

    Attributes:
        id: Unique identifier (autoincrementing integer), following this
            repo's join-table convention (e.g. ``ItemBlockAssignment``).
        customer_account_id: Foreign key to the linked ``CustomerAccount``.
        organization_id: Foreign key to the linked ``Organization``.
        first_claimed_at: Timestamp of the first successful claim that
            established this link (re-claims don't update it).
    """

    __tablename__ = "customer_account_org_link"
    __table_args__ = (
        db.UniqueConstraint(
            "customer_account_id",
            "organization_id",
            name="uq_customer_account_org_link",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    customer_account_id = db.Column(
        Uuid,
        db.ForeignKey("customer_account.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    organization_id = db.Column(
        Uuid,
        db.ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    first_claimed_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    def __repr__(self) -> str:
        """Return string representation of the link."""
        return (
            f"<CustomerAccountOrgLink account={self.customer_account_id} "
            f"org={self.organization_id}>"
        )
