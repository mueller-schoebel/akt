"""``token_version`` column shared by every JWT principal model (AT-348).

User, SuperAdmin and CustomerAccount each carry a revocation counter that
every token embeds as its ``tv`` claim; see
``app.features.membership.auth.domain.token_version`` for how it is checked.
"""

from sqlalchemy import inspect as sa_inspect

from app import db


class TokenVersionMixin:
    """Adds ``token_version`` and ends existing sessions whenever a stored password changes."""

    token_version = db.Column(db.Integer, nullable=False, default=0, server_default="0")

    def _revoke_sessions_on_password_change(self) -> None:
        """Bump ``token_version`` if this row already exists (a new row has no sessions yet)."""
        state = sa_inspect(self, raiseerr=False)
        if state is not None and state.persistent:
            self.token_version = (self.token_version or 0) + 1
