"""Access-token minting for demo-org visitors (AT-152 hardening).

Demo sessions differ from normal logins in two ways:

- The access token lives only ``DEMO_ACCESS_TOKEN_MINUTES`` (default 15), and
  never longer than the demo org itself has left to live.
- No refresh token is created or returned. A visitor who needs a new session
  clicks "Demo ausprobieren" again, which goes through the rate limit.

Claims are the same as a normal user token (``principal_claims``), so the
existing per-request principal lookup and token-version revocation apply.
"""

import uuid
from datetime import UTC, datetime, timedelta

from flask_jwt_extended import create_access_token

from app.features.membership.auth.domain.token_issuance import principal_claims
from app.features.membership.auth.domain.user_model import User


def mint_demo_access_token(user: User, lifetime: timedelta) -> str:
    """Create a short-lived access token for a demo-org user. No refresh token.

    Args:
        user: The demo-org user (role ``demo``) the session is for.
        lifetime: How long the access token stays valid. The caller caps it.

    Returns:
        str: The encoded access JWT.
    """
    claims = principal_claims(user)
    claims["fid"] = str(uuid.uuid4())
    claims["auth_time"] = int(datetime.now(UTC).timestamp())
    return str(
        create_access_token(
            identity=str(user.id),
            additional_claims=claims,
            expires_delta=lifetime,
        )
    )
