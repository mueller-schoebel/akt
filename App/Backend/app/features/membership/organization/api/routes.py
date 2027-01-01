"""Super-Admin-only organization lifecycle API routes (lifecycle and PWA switch audited, #1069, #1076).

Every route here is guarded by ``super_admin_required`` (see
``app/core/shared/utils/auth.py``) — a SuperAdmin JWT carries no
``organization_id`` claim, so these routes are unreachable by any
org-scoped ``User`` token, admin or not. Domain exceptions (``NotFoundError``,
``ValidationError``) are raised directly and handled by the global error handler
(``register_api_error_handlers`` in ``app/core/shared/utils/errors.py``) — no
route-level try/except, matching ``user_routes.py``'s pattern.
"""

import secrets

from flask_restx import Namespace, Resource

from app.core.shared.common_models import error_model
from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.auth import super_admin_required
from app.features.membership.organization.api.api_models import (
    organization_create_model,
    organization_create_response,
    organization_pwa_enabled_response,
    organization_pwa_enabled_update,
    organization_response,
    organization_slug_availability_response,
    platform_stats_response,
    usage_stats_response,
)
from app.features.membership.organization.domain import super_admin_org_audit
from app.features.membership.organization.domain.org_feature_flag import (
    XLSX_IMPORT_FLAG,
    OrgFeatureFlag,
)
from app.features.membership.organization.domain.organization_deletion_service import (
    OrganizationDeletionService,
)
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)
from app.features.membership.organization.domain.organization_stats_service import (
    OrganizationStatsService,
)
from app.features.membership.organization.domain.platform_analytics_service import (
    PlatformAnalyticsService,
)
from app.features.membership.organization.domain.usage_event_service import (
    UsageEventService,
)

organization_ns = Namespace(
    "organizations", description="Super-Admin organization lifecycle management"
)


@organization_ns.route("")
class OrganizationList(Resource):
    """List and create organizations (Super Admin only)."""

    @organization_ns.doc("list_organizations", security="jwt")
    @organization_ns.response(200, "List of organizations with stats", [organization_response])
    @organization_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """List every organization (active and soft-deleted) with live aggregate stats."""
        organizations = OrganizationService.list_organizations()
        xlsx_import = OrgFeatureFlag.overrides(XLSX_IMPORT_FLAG)
        return [
            {
                **org.to_dict(),
                "xlsx_import_override": xlsx_import.get(org.id),
                "stats": OrganizationStatsService.get_stats(org),
            }
            for org in organizations
        ], 200

    @organization_ns.doc("create_organization", security="jwt")
    @organization_ns.expect(organization_create_model, validate=True)
    @organization_ns.response(201, "Organization created", organization_create_response)
    @organization_ns.response(400, "Validation error", error_model)
    @organization_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def post(self):
        """Create a new organization and its first Org Admin.

        Generates a random temp password for the admin (never client-
        supplied) and returns it exactly once — the frontend must not
        re-fetch or re-display it (spec §3). The service still takes the
        password as an input (AT-149); only this route generates one.
        """
        data = organization_ns.payload or {}
        temp_password = secrets.token_urlsafe(12)
        organization, admin = OrganizationService.create_organization(
            name=data["name"],
            slug=data["slug"],
            admin_username=data["admin_username"],
            admin_email=data["admin_email"],
            admin_password=temp_password,
        )
        super_admin_org_audit.organization_created(organization.id, admin.id)
        return {
            "organization": organization.to_dict(),
            "admin": admin.to_dict(),
            "temp_password": temp_password,
        }, 201


@organization_ns.route("/platform-stats")
class OrganizationPlatformStats(Resource):
    """Platform-wide aggregate stats across every active organization (Super Admin only)."""

    @organization_ns.doc("get_platform_stats", security="jwt")
    @organization_ns.response(200, "Platform-wide stats", platform_stats_response)
    @organization_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Return platform-wide customer-account and push-subscriber stats."""
        return PlatformAnalyticsService.get_platform_stats(), 200


@organization_ns.route("/usage-stats")
class OrganizationUsageStats(Resource):
    """AT-154: aggregate app-usage stats across every organization (Super Admin only)."""

    @organization_ns.doc("get_usage_stats", security="jwt")
    @organization_ns.response(200, "Usage stats", usage_stats_response)
    @organization_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Return aggregate feature-usage stats (draws, item/donor/customer creation, logins)."""
        return UsageEventService.get_platform_usage_stats(), 200


@organization_ns.route("/check-slug/<string:slug>")
class OrganizationSlugAvailability(Resource):
    """Check whether a candidate slug is free to use (Super Admin only)."""

    @organization_ns.doc("check_organization_slug_availability", security="jwt")
    @organization_ns.response(200, "Slug availability", organization_slug_availability_response)
    @organization_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self, slug):
        """Return whether `slug` is currently free.

        A best-effort live-feedback check for the create-organization
        form — `POST /` still enforces uniqueness itself regardless of
        what this endpoint returned, since the slug can be taken by
        another request in between.
        """
        return {"available": OrganizationService.is_slug_available(slug)}, 200


@organization_ns.route("/<uuid:organization_id>")
class OrganizationDetail(Resource):
    """Delete an organization (Super Admin only)."""

    @organization_ns.doc("delete_organization", security="jwt")
    @organization_ns.response(200, "Organization deleted", organization_response)
    @organization_ns.response(400, "Validation error", error_model)
    @organization_ns.response(403, "Super admin access required", error_model)
    @organization_ns.response(404, "Organization not found", error_model)
    @super_admin_required
    def delete(self, organization_id):
        """Delete an organization.

        Soft-deletes any regular organization (30-day restore window,
        existing behavior). Hard-deletes the demo org immediately instead
        — see ``OrganizationDeletionService.delete_organization``'s docstring.
        """
        result = OrganizationDeletionService.delete_organization(organization_id)
        super_admin_org_audit.organization_deleted(organization_id)
        return result, 200


@organization_ns.route("/<uuid:organization_id>/restore")
class OrganizationRestore(Resource):
    """Restore a soft-deleted organization (Super Admin only)."""

    @organization_ns.doc("restore_organization", security="jwt")
    @organization_ns.response(200, "Organization restored", organization_response)
    @organization_ns.response(400, "Validation error", error_model)
    @organization_ns.response(403, "Super admin access required", error_model)
    @organization_ns.response(404, "Organization not found", error_model)
    @super_admin_required
    def post(self, organization_id):
        """Restore a soft-deleted organization, if still within the 30-day window."""
        organization = OrganizationDeletionService.restore_organization(organization_id)
        super_admin_org_audit.organization_restored(organization_id)
        return organization.to_dict(), 200


@organization_ns.route("/<uuid:organization_id>/pwa-enabled")
class OrganizationPwaEnabled(Resource):
    """Enable or disable the customer-facing PWA for one organization (Super Admin only)."""

    @organization_ns.doc("update_organization_pwa_enabled", security="jwt")
    @organization_ns.expect(organization_pwa_enabled_update)
    @organization_ns.response(200, "pwa_enabled updated", organization_pwa_enabled_response)
    @organization_ns.response(400, "Validation error", error_model)
    @organization_ns.response(403, "Super admin access required", error_model)
    @organization_ns.response(404, "Organization not found", error_model)
    @super_admin_required
    def put(self, organization_id):
        """Set the organization's `pwa_enabled` flag (HAP-49); audited with old and new value (#1076).

        Enforced at the true choke point — every slug-addressed, unauthenticated
        customer-portal/PWA endpoint resolves its organization through
        ``resolve_public_org``, which raises ``organization.pwa_disabled`` while
        this flag is off — this route is only the Super-Admin control surface.

        Raises:
            ValidationError: If `enabled` is missing or not a real boolean
                — ``expect()`` above is Swagger documentation only,
                Flask-RESTX does not enforce it at runtime (same gap noted
                on the demo-feature/xlsx-import settings routes).
        """
        data = organization_ns.payload or {}
        if "enabled" not in data or not isinstance(data["enabled"], bool):
            raise ValidationError("'enabled' must be a boolean", error_code="organization.pwa_enabled_field_invalid")  # noqa: TRY003
        organization, previous = OrganizationService.set_pwa_enabled(organization_id, data["enabled"])
        super_admin_org_audit.pwa_enabled_set(organization_id, previous, organization.pwa_enabled)
        return {"pwa_enabled": organization.pwa_enabled}, 200
