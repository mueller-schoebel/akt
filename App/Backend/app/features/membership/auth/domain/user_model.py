"""User model for authentication and user management."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import bcrypt
from email_validator import EmailNotValidError, validate_email
from sqlalchemy import UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, relationship

from app import Base, db
from app.core.shared.db.token_version_mixin import TokenVersionMixin
from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.user_validation import exceeds_bcrypt_limit

if TYPE_CHECKING:
    from app.features.membership.auth.domain.token_blacklist_model import TokenBlacklist
    from app.features.membership.auth.domain.user_permission_model import UserPermission


class User(TokenVersionMixin, Base):
    """User model for authentication.

    Each user belongs to exactly one organization (``organization_id``).
    ``username``/``email`` are unique per organization, not globally — two
    organizations may each have a user named e.g. "admin".
    """

    __tablename__ = "user"
    __table_args__ = (
        UniqueConstraint("organization_id", "username", name="uq_user_org_username"),
        UniqueConstraint("organization_id", "email", name="uq_user_org_email"),
    )

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(
        Uuid, db.ForeignKey("organizations.id"), nullable=False
    )
    username = db.Column(db.String(80), nullable=False, index=True)
    email = db.Column(db.String(120), nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    role = db.Column(
        db.String(20), default="user", nullable=False
    )  # 'user', 'admin'
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    last_login = db.Column(db.DateTime)

    # Relationships
    revoked_tokens: Mapped[list["TokenBlacklist"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    permissions: Mapped[list["UserPermission"]] = relationship(
        "UserPermission", back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self):
        """Return string representation of user."""
        return f"<User {self.username}>"

    def set_password(self, password):
        """Hash and set the user's password."""
        if not password or len(password) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if exceeds_bcrypt_limit(password):
            raise ValueError("Password must not exceed 72 bytes")
        # bcrypt requires bytes, returns bytes
        password_bytes = password.encode("utf-8")
        salt = bcrypt.gensalt()
        hashed = bcrypt.hashpw(password_bytes, salt)
        self.password_hash = hashed.decode("utf-8")
        self._revoke_sessions_on_password_change()

    def check_password(self, password):
        """Verify the user's password (over 72 bytes never matches; bcrypt would raise)."""
        if exceeds_bcrypt_limit(password):
            return False
        password_bytes = password.encode("utf-8")
        password_hash_bytes = self.password_hash.encode("utf-8")
        return bcrypt.checkpw(password_bytes, password_hash_bytes)

    def is_in_demo_org(self) -> bool:
        """Return whether this user's organization is the singleton demo org.

        Used to let the frontend hide admin-only affordances that make no
        sense for the shared demo org (e.g. user management, AT-152) —
        never relied upon for backend enforcement of anything
        security-sensitive; those checks always re-read
        ``Organization.is_demo`` directly (see
        ``UserService.reject_if_demo_org``).

        Returns:
            bool: True if the user's organization has ``is_demo=True``.
        """
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        organization = db.session.get(Organization, self.organization_id)
        return bool(organization and organization.is_demo)

    def get_currency(self) -> str:
        """Return this user's organization's currency code (AT-200).

        Mirrors `is_in_demo_org`'s lazy-lookup pattern — added to every
        auth response (register/login/profile) the same way `is_demo_org`
        is, rather than duplicated as a stored column on `User` itself.

        Returns:
            str: The organization's ISO 4217 currency code, or "EUR" if
                the organization can't be found (should not happen in
                practice — every User has a valid organization_id).
        """
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        organization = db.session.get(Organization, self.organization_id)
        return organization.currency if organization else "EUR"

    def is_pwa_enabled(self) -> bool:
        """Return whether this user's organization has the customer PWA enabled (AT-235).

        Added to every auth response next to `is_demo_org`/`currency` so the
        admin UI can lock ticket/QR actions without a Super-Admin-only
        organization lookup. Display hint only — the backend enforces the
        flag itself via `require_pwa_enabled`.

        Returns:
            bool: The organization's `pwa_enabled`, or False if it can't be found.
        """
        from app.features.membership.organization.domain.organization_model import (
            Organization,
        )

        organization = db.session.get(Organization, self.organization_id)
        return bool(organization and organization.pwa_enabled)

    @staticmethod
    def validate_email_format(email):
        """Validate email format."""
        try:
            # check_deliverability=False to avoid DNS lookups in tests
            valid = validate_email(email, check_deliverability=False)
        except EmailNotValidError as e:
            # Not the library's text in the response (F-9); it stays on the chained cause.
            raise ValidationError("Invalid email address", error_code="user.email_invalid") from e
        else:
            return valid.normalized

    def to_dict(self, include_sensitive=False):
        """Convert user to dictionary."""
        data = {
            "id": self.id,
            "organization_id": str(self.organization_id),
            "username": self.username,
            "email": self.email,
            "is_active": self.is_active,
            "role": self.role,
            "permissions": [p.feature for p in self.permissions],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login": self.last_login.isoformat() if self.last_login else None,
        }
        if include_sensitive:
            data["password_hash"] = self.password_hash
        return data
