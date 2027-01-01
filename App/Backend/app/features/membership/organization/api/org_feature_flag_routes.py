"""Super-Admin routes for per-organization feature-flag overrides (#48).

Mounted at ``/api/admin/organizations``, next to the ``/pwa-enabled`` switch in
``routes.py``; a separate file because of the 200-line limit. The path parameter
must be called ``organization_id``: the audit-token guard reads it.
"""

from flask_restx import Namespace, Resource

from app import db
from app.core.shared.common_models import error_model
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.core.shared.utils.auth import super_admin_required
from app.features.membership.organization.api.api_models import (
    organization_xlsx_import_override,
    organization_xlsx_import_update,
)
from app.features.membership.organization.domain import super_admin_org_audit
from app.features.membership.organization.domain.org_feature_flag import (
    XLSX_IMPORT_FLAG,
    OrgFeatureFlag,
)
from app.features.membership.organization.domain.organization_model import Organization

org_feature_flag_ns = Namespace(
    "organization-feature-flags", description="Super-Admin feature flags per organization"
)


@org_feature_flag_ns.route("/<uuid:organization_id>/xlsx-import")
class OrganizationXlsxImport(Resource):
    """Override the global Excel-import flag for one organization (Super Admin only)."""

    @org_feature_flag_ns.doc("update_organization_xlsx_import", security="jwt")
    @org_feature_flag_ns.expect(organization_xlsx_import_update)
    @org_feature_flag_ns.response(200, "Override updated", organization_xlsx_import_override)
    @org_feature_flag_ns.response(400, "Validation error", error_model)
    @org_feature_flag_ns.response(403, "Super admin access required", error_model)
    @org_feature_flag_ns.response(404, "Organization not found", error_model)
    @super_admin_required
    def put(self, organization_id):
        """Set the override (``true``/``false``) or clear it with ``null``; audited with old and new value.

        The import routes enforce the resulting value
        (``OrgFeatureFlag.is_enabled``); this route is only the control surface.

        Raises:
            ValidationError: If ``enabled`` is missing or neither a boolean nor null.
            NotFoundError: If no organization with this id exists.
        """
        data = org_feature_flag_ns.payload or {}
        if "enabled" not in data or not isinstance(data["enabled"], bool | None):
            raise ValidationError(  # noqa: TRY003
                "'enabled' must be a boolean or null",
                error_code="organization.xlsx_import_override_invalid",
            )
        if db.session.get(Organization, organization_id) is None:
            raise NotFoundError("Organization not found", error_code="organization.not_found")
        enabled = data["enabled"]
        previous = OrgFeatureFlag.set_override(XLSX_IMPORT_FLAG, organization_id, enabled)
        super_admin_org_audit.xlsx_import_override_set(organization_id, previous, enabled)
        return {"xlsx_import_override": enabled}, 200
