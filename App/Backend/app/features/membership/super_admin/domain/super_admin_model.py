"""SuperAdmin model — a role-less, organization-independent global admin account."""

from datetime import UTC, datetime
from typing import Any

import bcrypt

from app import Base, db
from app.core.shared.db.token_version_mixin import TokenVersionMixin
from app.core.shared.utils.user_validation import exceeds_bcrypt_limit
from app.core.shared.utils.utc_iso import utc_iso


class SuperAdmin(TokenVersionMixin, Base):
    """SuperAdmin model for the global, organization-independent admin account.

    Unlike ``User``, a SuperAdmin is not scoped to any organization and has
    no ``role`` field — per the epic's 2026-07-23 decision, Super Admins
    manage organizations at an aggregate level only and are, by design,
    incapable of accessing individual organizations' data. AT-150 builds
    the actual login/JWT flow on top of this model.

    Attributes:
        id: Unique identifier.
        username: Login username (globally unique — there is no org scoping).
        email: Contact email (globally unique).
        password_hash: Bcrypt password hash.
        created_at: Timestamp when the account was created.
    """

    __tablename__ = "super_admin"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    def set_password(self, password: str) -> None:
        """Hash and set the super admin's password."""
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
        """Verify the super admin's password (over 72 bytes never matches; bcrypt would raise)."""
        if exceeds_bcrypt_limit(password):
            return False
        password_bytes = password.encode("utf-8")
        password_hash_bytes = self.password_hash.encode("utf-8")
        return bcrypt.checkpw(password_bytes, password_hash_bytes)

    def to_dict(self) -> dict[str, Any]:
        """Convert super admin to dictionary (excludes password hash)."""
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "created_at": utc_iso(self.created_at),
        }

    def __repr__(self) -> str:
        """Return string representation of super admin."""
        return f"<SuperAdmin {self.username}>"
