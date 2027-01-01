"""Org-admin self-service organization settings (AT-200).

Unlike ``organization/api/routes.py`` (Super-Admin-only, arbitrary
``organization_id`` in the URL), every route here is guarded by
``admin_required`` and always acts on the calling admin's OWN
organization, resolved via ``get_current_organization()`` — never a
path parameter, so one org-admin can never touch another org's settings.
"""

from flask import request
from flask_restx import Namespace, Resource

from app.core.shared.common_models import error_model
from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.auth import admin_required
from app.features.membership.organization.api.self_service_api_models import (
    organization_currency_response,
    organization_currency_update,
    organization_retention_preview,
    organization_retention_response,
    organization_retention_update,
)
from app.features.membership.organization.domain.current_organization import (
    get_current_organization,
)
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)
from app.features.membership.organization.domain.retention_policy import (
    RETENTION_MAX_MONTHS,
    RETENTION_MIN_MONTHS,
    effective_months,
    platform_defaults,
    validate_months,
)
from app.features.membership.organization.domain.retention_preview import (
    preview_overrides,
)
from app.features.membership.organization.domain.retention_service import (
    RetentionService,
)

organization_self_service_ns = Namespace(
    "organization-self-service", description="Org-admin self-service organization settings"
)


@organization_self_service_ns.route("/currency")
class OrganizationCurrency(Resource):
    """Set the calling org-admin's own organization's currency."""

    @organization_self_service_ns.doc("update_organization_currency", security="jwt")
    @organization_self_service_ns.expect(organization_currency_update)
    @organization_self_service_ns.response(200, "Currency updated", organization_currency_response)
    @organization_self_service_ns.response(400, "Validation error", error_model)
    @organization_self_service_ns.response(403, "Admin access required", error_model)
    @admin_required
    def put(self):
        """Set the calling org-admin's own organization's currency (AT-200).

        Raises:
            ValidationError: If `currency` is missing or not a string
                (`organization.currency_field_invalid`), or not a
                recognized ISO 4217 code
                (`organization.invalid_currency`, raised by
                `OrganizationService.set_currency`).
        """
        data = organization_self_service_ns.payload or {}
        if "currency" not in data or not isinstance(data["currency"], str):
            raise ValidationError("'currency' must be a string", error_code="organization.currency_field_invalid")  # noqa: TRY003

        organization = get_current_organization()
        updated = OrganizationService.set_currency(organization.id, data["currency"])
        return {"currency": updated.currency}, 200


def _retention_payload(organization) -> dict:
    """Build the retention settings response incl. the read-only preview."""
    customer, donor = effective_months(organization)
    default_customer, default_donor = platform_defaults()
    preview = RetentionService.run_for_org(organization.id, execute=False)
    return {
        "customer_retention_months": organization.customer_retention_months,
        "donor_retention_months": organization.donor_retention_months,
        "effective_customer_months": customer,
        "effective_donor_months": donor,
        "default_customer_months": default_customer,
        "default_donor_months": default_donor,
        "min_months": RETENTION_MIN_MONTHS,
        "max_months": RETENTION_MAX_MONTHS,
        "affected_customers": preview.customers,
        "affected_donors": preview.donators,
        "spared_customers_open_prize": preview.customers_blocked_open_prize,
    }


@organization_self_service_ns.route("/retention")
class OrganizationRetention(Resource):
    """Read and set the calling org-admin's retention periods (AT-208)."""

    @organization_self_service_ns.doc("get_organization_retention", security="jwt")
    @organization_self_service_ns.response(
        200, "Retention settings", organization_retention_response
    )
    @organization_self_service_ns.response(403, "Admin access required", error_model)
    @admin_required
    def get(self):
        """Return the retention settings and how many people they affect now."""
        return _retention_payload(get_current_organization()), 200

    @organization_self_service_ns.doc("update_organization_retention", security="jwt")
    @organization_self_service_ns.expect(organization_retention_update)
    @organization_self_service_ns.response(
        200, "Retention updated", organization_retention_response
    )
    @organization_self_service_ns.response(400, "Validation error", error_model)
    @organization_self_service_ns.response(403, "Admin access required", error_model)
    @admin_required
    def put(self):
        """Set both retention periods; ``null`` resets one to the platform default.

        Raises:
            ValidationError: If a key is missing, not an int/null, or neither
                0 nor within 12..120 (`retention.customer_months_invalid`,
                `retention.donor_months_invalid`).
        """
        data = organization_self_service_ns.payload or {}
        values = {}
        for field, key in (("customer", "customer_retention_months"), ("donor", "donor_retention_months")):
            if key not in data:
                validate_months(None, field)
            values[key] = None if data[key] is None else validate_months(data[key], field)
        organization = RetentionService.set_overrides(
            get_current_organization().id,
            values["customer_retention_months"],
            values["donor_retention_months"],
        )
        return _retention_payload(organization), 200


@organization_self_service_ns.route("/retention/preview")
class OrganizationRetentionPreview(Resource):
    """Preview new retention periods of the calling org-admin's organization."""

    @organization_self_service_ns.doc("preview_organization_retention", security="jwt")
    @organization_self_service_ns.param(
        "customer_retention_months", "0 = never, 12-120, or 'default' (platform default)", _in="query"
    )
    @organization_self_service_ns.param(
        "donor_retention_months", "0 = never, 12-120, or 'default' (platform default)", _in="query"
    )
    @organization_self_service_ns.response(200, "Preview", organization_retention_preview)
    @organization_self_service_ns.response(400, "Validation error", error_model)
    @organization_self_service_ns.response(403, "Admin access required", error_model)
    @admin_required
    def get(self):
        """Tell if new periods are shorter and how many people are due; saves nothing.

        Raises:
            ValidationError: If a value is missing or invalid
                (`retention.customer_months_invalid`,
                `retention.donor_months_invalid`).
        """
        months = {}
        for field in ("customer", "donor"):
            key = f"{field}_retention_months"
            is_default = request.args.get(key) == "default"
            months[field] = (
                None if is_default else validate_months(request.args.get(key, type=int), field)
            )
        preview = preview_overrides(
            get_current_organization().id, months["customer"], months["donor"]
        )
        return {
            "shortened": preview.shortened,
            "affected_customers": preview.customers,
            "affected_donors": preview.donators,
            "spared_customers_open_prize": preview.customers_blocked_open_prize,
        }, 200
