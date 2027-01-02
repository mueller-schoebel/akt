"""API route telling what deleting a customer would do."""

from flask_restx import Resource, fields

from app.core.shared.common_models import error_model
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.utils.auth import feature_permission_required
from app.features.membership.customer.api.api_models import customer_ns
from app.features.membership.customer.domain.customer_deletion_preview import (
    preview_customer_deletion,
)

customer_deletion_preview_response = customer_ns.model(
    "CustomerDeletionPreview",
    {
        "outcome": fields.String(required=True, enum=["deleted", "anonymized"]),
        "open_prizes": fields.Integer(required=True, description="Prizes not handed out yet"),
    },
)


@customer_ns.route("/<int:customer_id>/deletion-preview")
@customer_ns.param("customer_id", "Customer ID")
class CustomerDeletionPreview(Resource):
    """Consequences of deleting a customer."""

    @customer_ns.doc("preview_customer_deletion", security="jwt")
    @customer_ns.response(200, "Success", customer_deletion_preview_response)
    @customer_ns.response(404, "Customer not found", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def get(self, customer_id):
        """Say whether a delete removes or anonymizes the customer. Changes nothing."""
        return preview_customer_deletion(get_current_org_session(), customer_id), 200
