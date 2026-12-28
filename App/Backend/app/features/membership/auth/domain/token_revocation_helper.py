"""Decodes a refresh token sent in a logout body — split out of auth_service.py (200-line convention).

Only the legacy customer ``/account/logout`` accepts a body ``refresh_token``
(old PWA bundles, removed in #996 PR 4). The caller revokes the returned claims
together with the access token via ``token_family.revoke_session_tokens``, so the
owner columns come from ``owner_ids(claims)`` and the session family is revoked
the same way as in the cookie logouts.
"""

from flask_jwt_extended import decode_token
from flask_jwt_extended.exceptions import JWTExtendedException
from jwt.exceptions import PyJWTError

from app.core.config.constants import TOKEN_TYPE_REFRESH


def decode_paired_refresh_token(encoded_token: str | None, access_claims: dict) -> dict | None:
    """Return the claims of a body refresh token that belongs to the caller, else None.

    No-ops (None) on a missing/invalid/expired token, a non-refresh token, or a
    token of another subject or principal type than the verified access token:
    logout must not fail because of it, and a caller must not revoke someone
    else's session with a token it happens to hold.

    Args:
        encoded_token: The raw JWT string from the request body.
        access_claims: Verified claims of the caller's access token.

    Returns:
        dict | None: The refresh token's verified claims, or None.
    """
    if not encoded_token or not isinstance(encoded_token, str):
        return None
    try:
        claims = decode_token(encoded_token)
    except (JWTExtendedException, PyJWTError):
        return None
    if claims.get("type") != TOKEN_TYPE_REFRESH:
        return None
    same_owner = claims.get("sub") == access_claims.get("sub") and claims.get("principal_type") == access_claims.get(
        "principal_type"
    )
    return claims if same_owner else None
