"""Super-Admin platform default for customer/donor retention (AT-208).

Mounted at ``/api/admin/settings/retention-defaults``. Organizations without
their own override (see ``self_service_routes``) use these values.
"""

from flask import request
from flask_restx import Namespace, Resource

from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import super_admin_required
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.retention_policy import (
    CUSTOMER_DEFAULT_KEY,
    DONOR_DEFAULT_KEY,
    platform_defaults,
    validate_months,
)
from app.features.membership.organization.domain.retention_preview import (
    preview_defaults,
)

retention_defaults_ns = Namespace(
    "admin-retention-defaults", description="Super-Admin default retention for customer/donor data"
)


@retention_defaults_ns.route("")
class RetentionDefaultsSetting(Resource):
    """Get and set the platform-wide retention defaults (Super Admin only)."""

    @retention_defaults_ns.doc("get_retention_defaults", security="jwt")
    @retention_defaults_ns.response(200, "Retention defaults retrieved")
    @retention_defaults_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Return the default retention months for customers and donors."""
        customer, donor = platform_defaults()
        return {"customer_retention_months": customer, "donor_retention_months": donor}, 200

    @retention_defaults_ns.doc("put_retention_defaults", security="jwt")
    @retention_defaults_ns.expect(
        {"customer_retention_months": {"type": "integer"}, "donor_retention_months": {"type": "integer"}}
    )
    @retention_defaults_ns.response(200, "Retention defaults updated")
    @retention_defaults_ns.response(400, "Validation error", error_model)
    @retention_defaults_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def put(self):
        """Set both defaults (0 = never, otherwise 12..120 months).

        Raises:
            ValidationError: If a value is missing or invalid
                (`retention.customer_months_invalid`,
                `retention.donor_months_invalid`).
        """
        data = retention_defaults_ns.payload or {}
        customer = validate_months(data.get("customer_retention_months"), "customer")
        donor = validate_months(data.get("donor_retention_months"), "donor")
        AppSetting.set_int(CUSTOMER_DEFAULT_KEY, customer)
        AppSetting.set_int(DONOR_DEFAULT_KEY, donor)
        return {"customer_retention_months": customer, "donor_retention_months": donor}, 200


@retention_defaults_ns.route("/preview")
class RetentionDefaultsPreview(Resource):
    """Preview new platform-wide retention defaults (Super Admin only)."""

    @retention_defaults_ns.doc("preview_retention_defaults", security="jwt")
    @retention_defaults_ns.param("customer_retention_months", "0 = never, otherwise 12-120", _in="query")
    @retention_defaults_ns.param("donor_retention_months", "0 = never, otherwise 12-120", _in="query")
    @retention_defaults_ns.response(200, "Counts per group; organizations with an own period are not counted")
    @retention_defaults_ns.response(400, "Validation error", error_model)
    @retention_defaults_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Tell if new defaults are shorter and how many people are due; saves nothing.

        Raises:
            ValidationError: If a value is missing or invalid
                (`retention.customer_months_invalid`,
                `retention.donor_months_invalid`).
        """
        preview = preview_defaults(
            validate_months(request.args.get("customer_retention_months", type=int), "customer"),
            validate_months(request.args.get("donor_retention_months", type=int), "donor"),
        )
        return {
            "shortened": preview.shortened,
            "affected_organizations": preview.organizations,
            "affected_customers": preview.customers,
            "affected_donors": preview.donators,
            "spared_customers_open_prize": preview.customers_blocked_open_prize,
            "unchecked_organizations": preview.organizations_unchecked,
        }, 200
