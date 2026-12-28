"""Revoke every token a principal holds, without knowing their jtis (AT-348).

Tokens are not tracked per principal (the blacklist only knows revoked jtis
and AT-326 session families), so "revoke all" is a per-principal counter:
``token_version`` on User, SuperAdmin and CustomerAccount. Every token carries
the counter as its ``tv`` claim (``token_issuance.generate_tokens``); the
per-request principal check (``app.core.shared.utils.principal_lookup``)
already loads the row, so comparing the two costs no extra query. Bumping the
counter kills every token issued before, while tokens issued right after (even
in the same second, e.g. a session re-issued after a password change) are valid.

Tokens without a ``tv`` claim count as version 0, the column default.
"""

import uuid
from collections.abc import Iterable

from app import db
from app.features.membership.auth.domain.user_model import User

VERSION_CLAIM = "tv"


def revoke_principal_tokens(principal) -> None:
    """Bump ``principal.token_version`` so every token issued so far is rejected. The caller commits.

    Args:
        principal: A User, SuperAdmin or CustomerAccount.
    """
    principal.token_version = (principal.token_version or 0) + 1


def revoke_user_tokens(user_ids: Iterable[int]) -> None:
    """Revoke every token of the given Users in one UPDATE. The caller commits.

    Args:
        user_ids: The Users whose access and refresh tokens should stop working.
    """
    ids = list(user_ids)
    if ids:
        db.session.query(User).filter(User.id.in_(ids)).update(
            {User.token_version: User.token_version + 1}, synchronize_session="fetch"
        )


def revoke_org_user_tokens(organization_id: uuid.UUID) -> None:
    """Revoke every token of every User in ``organization_id`` in one UPDATE. The caller commits.

    Args:
        organization_id: The organization being soft-deleted.
    """
    db.session.query(User).filter(User.organization_id == organization_id).update(
        {User.token_version: User.token_version + 1}, synchronize_session="fetch"
    )


def is_token_stale(principal, claims: dict) -> bool:
    """Whether a token was issued before the principal's last revocation.

    Args:
        principal: The token's User, SuperAdmin or CustomerAccount.
        claims: The token's verified claims.

    Returns:
        True if the token's ``tv`` claim differs from the principal's current version.
    """
    return bool(claims.get(VERSION_CLAIM, 0) != (principal.token_version or 0))
