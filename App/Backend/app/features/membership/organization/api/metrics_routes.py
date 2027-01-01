"""Super-Admin platform metrics routes: read only, aggregates only.

Every figure gets its own endpoint below ``/api/admin/metrics``, so a page
section loads and fails on its own and new figures do not change existing
responses.
"""

from flask_restx import Namespace, Resource

from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import super_admin_required
from app.features.membership.organization.api.metrics_api_models import (
    organization_metrics_response,
)
from app.features.membership.organization.domain.org_metrics_service import (
    OrgMetricsService,
)

metrics_ns = Namespace("metrics", description="Super-Admin platform metrics (aggregates only)")


@metrics_ns.route("/organizations")
class OrganizationMetrics(Resource):
    """Usage counts per organization and week."""

    @metrics_ns.doc("get_organization_metrics", security="jwt")
    @metrics_ns.response(200, "Counts per organization and week", organization_metrics_response)
    @metrics_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Return usage counts per live, non-demo organization for the last 12 weeks."""
        return OrgMetricsService.get_organization_metrics(), 200
