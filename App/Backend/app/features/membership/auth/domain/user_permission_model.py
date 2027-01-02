"""UserPermission model for granular, per-user feature access control (AT-137-Model)."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import UniqueConstraint
from sqlalchemy.orm import Mapped, relationship

from app import Base, db
from app.core.config.constants import PERMISSION_FEATURE_MAX_LENGTH
from app.core.shared.utils.utc_iso import utc_iso

if TYPE_CHECKING:
    from app.features.membership.auth.domain.user_model import User


class UserPermission(Base):
    """Grants a single user access to a single feature.

    A row's presence is the grant — there is no boolean toggle, so the
    model stays purely additive (no permissions = no grants, not
    "everything denied" rows). ``feature`` is a free-text string rather
    than a DB enum, so new features can be introduced without a schema
    migration; the current known set lives in
    ``app.core.config.constants.PERMISSION_FEATURES`` and is enforced at
    the service layer (AT-137-Backend), not by this model.

    Admins (``User.role == "admin"``) are unaffected by this table —
    they retain full access via the existing ``admin_required`` check.
    ``UserPermission`` only grants finer-grained access to non-admin
    users; how the two interact at request time is decided in
    AT-137-Backend.
    """

    __tablename__ = "user_permissions"
    __table_args__ = (
        UniqueConstraint("user_id", "feature", name="uq_user_permissions_user_feature"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    feature = db.Column(db.String(PERMISSION_FEATURE_MAX_LENGTH), nullable=False)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="permissions")

    def __repr__(self):
        """Return string representation of UserPermission."""
        return f"<UserPermission user_id={self.user_id} feature={self.feature}>"

    def to_dict(self):
        """Convert permission grant to dictionary."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "feature": self.feature,
            "created_at": utc_iso(self.created_at),
        }
