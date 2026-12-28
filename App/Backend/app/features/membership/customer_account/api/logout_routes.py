"""Legacy Bearer logout of the customer portal (DSGVO-32-02).

Split out of routes.py to keep every file under this repo's 200-line
convention — registered on the same customer_account_ns via the import at
the bottom of routes.py, mirroring contact_routes.py. The cookie session has
its own ``/session/logout`` (``customer_session_routes.py``); this route stays
for PWA bundles from before #996 until PR 4 removes it.
"""

from flask import request
from flask_jwt_extended import get_jwt
from flask_restx import Resource

from app.core.shared.common_models import message_model
from app.core.shared.utils.auth import customer_account_required
from app.features.membership.auth.domain.token_family import revoke_session_tokens
from app.features.membership.auth.domain.token_revocation_helper import (
    decode_paired_refresh_token,
)
from app.features.membership.customer_account.api.api_models import (
    customer_account_ns,
)
from app.features.membership.customer_account.api.customer_auth_cookies import (
    json_clearing_customer_session,
)


@customer_account_ns.route("/logout")
class CustomerAccountLogout(Resource):
    """Revoke the calling account's current session server-side."""

    @customer_account_ns.doc("logout_customer_account", security="jwt")
    @customer_account_ns.response(200, "Logout successful", message_model)
    @customer_account_ns.response(401, "Missing, invalid, revoked or expired token")
    @customer_account_required
    def post(self):
        """Revoke the Bearer access token and its session family, delete the session cookies.

        Old PWA bundles call this before clearing their locally stored token, so
        a leaked token cannot outlive an explicit logout. Since #996 the access
        token carries the session family (``fid``): revoking the family also ends
        the HttpOnly refresh cookie that login set, which the old bundle cannot
        see. An optional body ``{"refresh_token": "..."}`` (pre-#996 tokens) is
        revoked too, but only if it belongs to the same account.
        """
        access_claims = get_jwt()
        data = request.get_json(silent=True) or {}
        refresh_claims = decode_paired_refresh_token(data.get("refresh_token"), access_claims)
        revoke_session_tokens([claims for claims in (access_claims, refresh_claims) if claims])
        return json_clearing_customer_session({"message": "Logout successful"})
