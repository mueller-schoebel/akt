"""Customer-account routes for delivery preferences and change-request withdrawal (HAP-44).

Lives in customer_portal (not membership/customer_account/api) so mainline
code never imports customer_portal (AB-2). Registered on the same
customer_account_ns via the import at the bottom of that package's routes.py.
"""

import uuid

from flask_restx import Resource, fields

from app import limiter
from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import (
    customer_account_required,
    get_current_customer_account_id,
)
from app.features.customer_portal.domain.delivery_preference_service import (
    DeliveryPreferenceService,
)
from app.features.customer_portal.domain.portal_change_request_service import (
    PortalChangeRequestService,
)
from app.features.membership.customer_account.api.api_models import (
    assignment_response,
    customer_account_ns,
)

delivery_preference_response = customer_account_ns.model(
    "CustomerAccountDeliveryPreference",
    {
        "preferred_delivery_method": fields.String(
            description="The account's preferred delivery method in this org, or null"
        ),
        "available_methods": fields.List(
            fields.String, description="Selectable delivery-method names"
        ),
        "applied_count": fields.Integer(
            description="PUT only: how many still-'offen' assignments were switched"
        ),
    },
)

delivery_preference_change_model = customer_account_ns.model(
    "CustomerAccountDeliveryPreferenceChange",
    {
        "delivery_method": fields.String(
            required=True, min_length=1, description="The chosen delivery method's name"
        ),
    },
)


@customer_account_ns.route("/delivery-preference/<string:org_slug>")
@customer_account_ns.param("org_slug", "The organization's public slug")
class CustomerAccountDeliveryPreference(Resource):
    """Read or set the calling account's preferred delivery method for one org."""

    @customer_account_ns.doc("customer_account_get_delivery_preference", security="jwt")
    @customer_account_ns.marshal_with(delivery_preference_response, skip_none=True)
    @customer_account_required
    def get(self, org_slug: str):
        """Return the preference (or null) and the org's selectable methods."""
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        return DeliveryPreferenceService.get_preference(customer_account_id, org_slug)

    @customer_account_ns.doc("customer_account_set_delivery_preference", security="jwt")
    @customer_account_ns.expect(delivery_preference_change_model, validate=True)
    @customer_account_ns.marshal_with(delivery_preference_response, skip_none=True)
    @customer_account_ns.response(400, "Validation error", error_model)
    @customer_account_ns.response(404, "No customer in this org", error_model)
    @customer_account_required
    @limiter.limit("30 per minute")
    def put(self, org_slug: str):
        """Store the preference and apply it to the account's still-"offen" assignments."""
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        data = customer_account_ns.payload or {}
        return DeliveryPreferenceService.set_preference(
            customer_account_id, org_slug, data["delivery_method"]
        )


@customer_account_ns.route(
    "/assignments/<string:org_slug>/<int:assignment_id>/change-request"
)
@customer_account_ns.param("org_slug", "The organization's public slug")
@customer_account_ns.param("assignment_id", "The DrawAssignment's id")
class CustomerAccountAssignmentChangeRequest(Resource):
    """Withdraw the calling account's own unresolved change request."""

    @customer_account_ns.doc("customer_account_withdraw_change_request", security="jwt")
    @customer_account_ns.marshal_with(assignment_response)
    @customer_account_ns.response(400, "No pending change", error_model)
    @customer_account_ns.response(404, "Not found", error_model)
    @customer_account_required
    @limiter.limit("30 per minute")
    def delete(self, org_slug: str, assignment_id: int):
        """Discard the pending change request without applying it."""
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        return PortalChangeRequestService.withdraw_change(
            customer_account_id, org_slug, assignment_id
        )
