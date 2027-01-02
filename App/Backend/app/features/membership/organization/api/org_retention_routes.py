"""Super-Admin org soft-delete retention setting routes (AT-216).

Split out of ``settings_routes.py`` to keep both files under the project's
200-line limit; mounted at ``/api/admin/settings/org-retention-days``.
"""

from flask import request
from flask_restx import Namespace, Resource

from app.core.shared.common_models import error_model
from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.auth import super_admin_required
from app.core.shared.utils.utc_iso import utc_iso
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.organization_deletion_service import (
    DEFAULT_ORG_RETENTION_DAYS,
    OrganizationDeletionService,
)

org_retention_ns = Namespace(
    "admin-org-retention", description="Super-Admin org soft-delete retention window"
)


@org_retention_ns.route("")
class OrgRetentionDaysSetting(Resource):
    """Get and set the soft-deleted-org retention window in days (Super Admin only)."""

    @org_retention_ns.doc("get_org_retention_days_setting", security="jwt")
    @org_retention_ns.response(200, "Org retention days setting retrieved")
    @org_retention_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Get the current org soft-delete retention window, in days.

        Returns the value of the ``org_retention_days`` app setting,
        defaulting to 30 (the prior hardcoded window) if never explicitly set.
        """
        org_retention_days = AppSetting.get_int("org_retention_days", default=DEFAULT_ORG_RETENTION_DAYS)
        return {"org_retention_days": org_retention_days}, 200

    @org_retention_ns.doc("put_org_retention_days_setting", security="jwt")
    @org_retention_ns.expect({"org_retention_days": {"type": "integer"}})
    @org_retention_ns.response(200, "Org retention days setting updated")
    @org_retention_ns.response(400, "Validation error", error_model)
    @org_retention_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def put(self):
        """Set the org soft-delete retention window, in days.

        Accepts a JSON body with an ``org_retention_days`` positive integer
        field, updates the setting, and returns the new value.

        Raises:
            ValidationError: If ``org_retention_days`` is missing, not an
                int, or not positive — both
                ``OrganizationDeletionService.restore_organization`` and
                ``find_organizations_pending_hard_delete`` read this same
                setting, so it must stay a single consistent value rather
                than a per-caller default.
        """
        data = org_retention_ns.payload or {}
        value = data.get("org_retention_days")
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValidationError(  # noqa: TRY003
                "'org_retention_days' must be a positive integer",
                error_code="org_retention.days_field_invalid",
            )
        AppSetting.set_int("org_retention_days", value)
        return {"org_retention_days": value}, 200


@org_retention_ns.route("/preview")
class OrgRetentionDaysPreview(Resource):
    """Preview which soft-deleted organizations a retention window would delete."""

    @org_retention_ns.doc("preview_org_retention_days", security="jwt")
    @org_retention_ns.param("days", "Candidate retention window in days (positive integer)", _in="query")
    @org_retention_ns.response(200, "Organizations that would be hard-deleted immediately")
    @org_retention_ns.response(400, "Validation error", error_model)
    @org_retention_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """List organizations the given retention window would hard-delete right away.

        The scheduler permanently drops every soft-deleted organization older
        than the window, so lowering it deletes already-expired organizations
        at the next run. The UI shows this list before saving (AT-216).

        Raises:
            ValidationError: If the ``days`` query parameter is missing or not
                a positive integer.
        """
        days = request.args.get("days", type=int)
        if days is None or days <= 0:
            raise ValidationError(  # noqa: TRY003
                "'days' must be a positive integer",
                error_code="org_retention.days_field_invalid",
            )
        organizations = OrganizationDeletionService.find_organizations_pending_hard_delete(days)
        return {
            "days": days,
            "organizations": [
                {
                    "id": str(org.id),
                    "name": org.name,
                    "slug": org.slug,
                    "deleted_at": utc_iso(org.deleted_at),
                }
                for org in organizations
            ],
        }, 200
