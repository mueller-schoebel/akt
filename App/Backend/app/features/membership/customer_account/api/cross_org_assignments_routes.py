"""Customer-account route for the cross-org "my prizes" listing (HAP-45).

Split out of routes.py purely to keep both files under this repo's
200-line convention — registered on the same customer_account_ns via the
import at the bottom of routes.py, mirroring how contact_routes.py and
notification_preferences_routes.py are imported.
"""

import uuid

from flask_restx import Resource

from app.core.shared.utils.auth import (
    customer_account_required,
    get_current_customer_account_id,
)
from app.features.customer_portal.domain.cross_org_assignment_service import (
    CrossOrgAssignmentService,
)
from app.features.membership.customer_account.api.api_models import (
    cross_org_assignment_response,
    customer_account_ns,
)


@customer_account_ns.route("/assignments")
class CustomerAccountAssignmentsAcrossOrgs(Resource):
    """List the calling account's DrawAssignments across every linked org (HAP-45)."""

    @customer_account_ns.doc("customer_account_assignments_across_orgs", security="jwt")
    @customer_account_ns.marshal_list_with(cross_org_assignment_response)
    @customer_account_required
    def get(self):
        """Return assignments via `customer_account_org_link`; an unclaimed org yields none."""
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        return CrossOrgAssignmentService.list_my_assignments_across_orgs(
            customer_account_id=customer_account_id
        )
