"""Customer-account routes for the Konto contact-details self-service.

Split out of routes.py purely to keep both files under this repo's
200-line convention — registered on the same customer_account_ns via the
import at the bottom of routes.py, mirroring how customer/api/routes.py
imports winning_number_routes.
"""

import uuid

from flask_restx import Resource

from app import limiter
from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import (
    customer_account_required,
    get_current_customer_account_id,
)
from app.features.customer_portal.domain.contact_self_service import (
    ContactSelfServiceService,
)
from app.features.membership.customer_account.api.api_models import (
    contact_change_model,
    contact_response,
    customer_account_ns,
)


@customer_account_ns.route("/contact/<string:org_slug>")
@customer_account_ns.param("org_slug", "The organization's public slug")
class CustomerAccountContact(Resource):
    """Read or propose the calling account's standalone contact details for one org."""

    @customer_account_ns.doc("customer_account_get_contact", security="jwt")
    @customer_account_ns.marshal_with(contact_response)
    @customer_account_required
    def get(self, org_slug: str):
        """Return the calling account's current contact fields for this org."""
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        return ContactSelfServiceService.get_contact(customer_account_id, org_slug)

    @customer_account_ns.doc("customer_account_propose_contact", security="jwt")
    @customer_account_ns.expect(contact_change_model, validate=True)
    @customer_account_ns.marshal_with(contact_response)
    @customer_account_ns.response(400, "Validation error", error_model)
    @customer_account_required
    @limiter.limit("30 per minute")
    def put(self, org_slug: str):
        """Stage a name/address change for organizer review — never applied directly."""
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        data = customer_account_ns.payload or {}
        return ContactSelfServiceService.propose_contact(
            customer_account_id=customer_account_id,
            org_slug=org_slug,
            first_name=data.get("first_name", ""),
            last_name=data.get("last_name", ""),
            street=data.get("street", ""),
            city=data.get("city", ""),
            postal_code=data.get("postal_code", ""),
        )
