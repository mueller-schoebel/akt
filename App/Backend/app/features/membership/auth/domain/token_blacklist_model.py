"""Token blacklist model for JWT token revocation (DSGVO-32-02: the real, DB-backed revocation store)."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Uuid
from sqlalchemy.orm import Mapped, relationship

from app import Base, db

if TYPE_CHECKING:
    from app.features.membership.auth.domain.user_model import User


class TokenBlacklist(Base):
    """Model to store revoked JWT tokens.

    A revoked token can belong to any of the three JWT principal types
    this app issues tokens for (see AuthService.generate_tokens): an
    org-admin ``User`` (``user_id`` set), a ``CustomerAccount``
    (``customer_account_id`` set), or a ``SuperAdmin`` (neither set — a
    SuperAdmin row isn't referenced here, since nothing besides the jti
    lookup below needs it). Exactly the revocation check
    (``is_jti_blacklisted``) is what ``JWTManager.token_in_blocklist_loader``
    calls on every authenticated request — the principal-id columns are
    metadata only, never read by that check.
    """

    __tablename__ = "token_blacklist"

    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(36), nullable=False, unique=True, index=True)
    token_type = db.Column(db.String(10), nullable=False)  # 'access' or 'refresh'
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    customer_account_id = db.Column(
        Uuid,
        db.ForeignKey("customer_account.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    # AT-326: session family (``fid`` claim) the token belongs to; a "family" marker
    # row has jti == family_id and revokes every token carrying that ``fid``.
    family_id = db.Column(db.String(36), nullable=True, index=True)
    revoked_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    expires_at = db.Column(db.DateTime, nullable=False)

    # Relationships
    user: Mapped["User"] = relationship(back_populates="revoked_tokens")

    def __repr__(self):
        """Return string representation of TokenBlacklist."""
        return f"<TokenBlacklist {self.jti}>"

    @staticmethod
    def is_jti_blacklisted(jti):
        """Check if a token JTI is blacklisted."""
        token = TokenBlacklist.query.filter_by(jti=jti).first()
        return token is not None

    @staticmethod
    def is_revoked(jti, family_id=None):
        """Check, in one indexed query, whether a token or its whole family is revoked.

        A family revocation is a marker row whose ``jti`` equals the family id, so
        both the token's own row and the marker are found by the unique ``jti`` index.
        """
        candidates = [jti, family_id] if family_id else [jti]
        return db.session.query(TokenBlacklist.id).filter(TokenBlacklist.jti.in_(candidates)).first() is not None

    def is_expired(self):
        """Check if the token has expired."""
        # Convert expires_at to timezone-aware if it's naive
        expires_at = self.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        return datetime.now(UTC) > expires_at

    def to_dict(self):
        """Convert token blacklist to dictionary."""
        return {
            "id": self.id,
            "jti": self.jti,
            "token_type": self.token_type,
            "user_id": self.user_id,
            "customer_account_id": str(self.customer_account_id)
            if self.customer_account_id
            else None,
            "family_id": self.family_id,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
        }
