"""Customer-account route listing an account's linked orgs (org-switcher).

Split out of routes.py to keep both files under this repo's 200-line
convention — registered on the same customer_account_ns via the import at
the bottom of routes.py, mirroring cross_org_assignments_routes.py.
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
    customer_account_ns,
    organization_summary_response,
)


@customer_account_ns.route("/organizations")
class CustomerAccountOrganizations(Resource):
    """List the orgs the calling account has ever claimed a prize in."""

    @customer_account_ns.doc("customer_account_organizations", security="jwt")
    @customer_account_ns.marshal_list_with(organization_summary_response)
    @customer_account_required
    def get(self):
        """Return this account's linked orgs; an account with no claims yields none."""
        customer_account_id = uuid.UUID(get_current_customer_account_id())
        return CrossOrgAssignmentService.list_my_organizations(
            customer_account_id=customer_account_id
        )
