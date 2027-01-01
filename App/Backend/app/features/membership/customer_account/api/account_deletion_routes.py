"""Routes for customer-initiated account/org-data deletion (HAP-50).

Split out of routes.py to keep every file under this repo's 200-line
convention — registered on the same customer_account_ns via the import at
the bottom of routes.py, mirroring contact_routes.py.
"""

import uuid

from flask import make_response
from flask_restx import Resource, marshal

from app import limiter
from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import (
    customer_account_required,
    get_current_customer_account_id,
)
from app.features.membership.customer_account.api.api_models import (
    customer_account_ns,
    org_data_deletion_response,
)
from app.features.membership.customer_account.api.customer_auth_cookies import (
    clear_customer_session_cookies,
    json_clearing_customer_session,
)
from app.features.membership.customer_account.domain.customer_account_deletion_service import (
    CustomerAccountDeletionService,
)


@customer_account_ns.route("/account")
class CustomerAccountDeletion(Resource):
    """Delete the calling account entirely (Konto screen's "delete my account")."""

    @customer_account_ns.doc("delete_customer_account", security="jwt")
    @customer_account_ns.response(204, "Account deleted")
    @customer_account_ns.response(409, "Not deleted yet, or busy: repeat", error_model)
    @customer_account_required
    def delete(self):
        """Hard-delete the calling CustomerAccount.

        Per-org Customer/WinningNumber rows are left in place (only
        unlinked) — see `CustomerAccountDeletionService.delete_account`'s
        docstring for why. To also erase a specific org's data, use
        `DELETE /account/org-data/<org_slug>` first. The response deletes the
        session cookies (#996); the refresh endpoint rejects them anyway once the
        account is gone.
        """
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        CustomerAccountDeletionService.delete_account(customer_account_id)
        return clear_customer_session_cookies(make_response("", 204))


@customer_account_ns.route("/account/org-data/<string:org_slug>")
@customer_account_ns.param("org_slug", "The organization's public slug")
class CustomerAccountOrgDataDeletion(Resource):
    """Erase the calling account's data in one org (Konto screen, per-org)."""

    @customer_account_ns.doc("delete_customer_account_org_data", security="jwt")
    @customer_account_ns.response(200, "Success", org_data_deletion_response)
    @customer_account_ns.response(404, "Organization not found", error_model)
    @customer_account_ns.response(403, "PWA disabled for this organization", error_model)
    @customer_account_ns.response(409, "Login not released yet, or busy: repeat", error_model)
    @customer_account_ns.response(429, "Too many requests")
    @customer_account_required
    @limiter.limit("10 per minute")
    def delete(self, org_slug: str):
        """Delete (or anonymize) this org's Customer/WinningNumber data for the calling account.

        See `CustomerAccountDeletionService.delete_org_data`'s docstring for
        the anonymize-instead-of-delete rule. If no other org uses the
        account, it is deleted too and the response deletes the session
        cookies, as `DELETE /account` does (#84).
        """
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        result = CustomerAccountDeletionService.delete_org_data(
            customer_account_id=customer_account_id, org_slug=org_slug
        )
        body = marshal(result, org_data_deletion_response)
        return json_clearing_customer_session(body) if result["account_deleted"] else body
