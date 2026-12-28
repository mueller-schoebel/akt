"""Public routes for the customer-facing portal (PWA Kunden App)."""

from flask import current_app
from flask_restx import Resource

from app.core.shared.common_models import error_model
from app.core.shared.exceptions import ValidationError
from app.features.customer_portal.api.api_models import (
    calendar_clock_response,
    customer_portal_ns,
    delivery_method_response,
    door_response,
    organization_response,
    status_response,
    vapid_public_key_response,
)
from app.features.customer_portal.domain.demo_calendar_clock_service import (
    DemoCalendarClockService,
)
from app.features.customer_portal.domain.portal_assignment_service import (
    PortalAssignmentService,
)
from app.features.customer_portal.domain.public_calendar_service import (
    PublicCalendarService,
)
from app.features.customer_portal.domain.public_organization_service import (
    PublicOrganizationService,
)


@customer_portal_ns.route("/status")
class CustomerPortalStatus(Resource):
    """Unauthenticated liveness check for the customer portal API surface."""

    @customer_portal_ns.doc("customer_portal_status")
    @customer_portal_ns.response(200, "Success", status_response)
    def get(self):
        """Confirm the public customer-portal namespace is reachable without auth."""
        return {"status": "ok"}, 200


@customer_portal_ns.route("/calendar/<string:org_slug>")
class PublicCalendar(Resource):
    """Public, unauthenticated Advent-calendar door list for one org, current year."""

    @customer_portal_ns.doc("public_calendar")
    @customer_portal_ns.marshal_list_with(door_response)
    def get(self, org_slug: str):
        """Return the 24-door public calendar for the given org slug and the current year.

        Args:
            org_slug: The organization's public slug.
        """
        return PublicCalendarService.get_calendar(org_slug)


@customer_portal_ns.route("/organization/<string:org_slug>")
class PublicOrganization(Resource):
    """Public, unauthenticated read of one org's display name for the PWA header."""

    @customer_portal_ns.doc("public_organization")
    @customer_portal_ns.marshal_with(organization_response)
    @customer_portal_ns.response(404, "Organization not found", error_model)
    def get(self, org_slug: str):
        """Return the organization's public name and slug.

        Args:
            org_slug: The organization's public slug.

        Raises:
            NotFoundError: If `org_slug` doesn't resolve to an active
                organization (`error_code="organization.not_found"`).
        """
        return PublicOrganizationService.get_organization(org_slug)


@customer_portal_ns.route("/calendar-clock/<string:org_slug>")
class PublicCalendarClock(Resource):
    """Public, unauthenticated read of an org's demo calendar-clock state."""

    @customer_portal_ns.doc("public_calendar_clock")
    @customer_portal_ns.marshal_with(calendar_clock_response)
    def get(self, org_slug: str):
        """Return the org's current simulated date, or null if using the real date.

        Args:
            org_slug: The organization's public slug.
        """
        simulated_date = DemoCalendarClockService.get_simulated_date(org_slug)
        return {
            "simulated_date": simulated_date.isoformat() if simulated_date else None
        }


@customer_portal_ns.route("/delivery-methods/<string:org_slug>/<int:year>")
class PublicDeliveryMethods(Resource):
    """Public, unauthenticated read of an org's configured delivery methods."""

    @customer_portal_ns.doc("public_delivery_methods")
    @customer_portal_ns.marshal_list_with(delivery_method_response)
    def get(self, org_slug: str, year: int):
        """Return the org's delivery methods for the given year.

        Args:
            org_slug: The organization's public slug.
            year: The Advent-calendar year.
        """
        return PortalAssignmentService.list_delivery_methods(org_slug, year)


@customer_portal_ns.route("/vapid-public-key")
class VapidPublicKey(Resource):
    """Public, unauthenticated read of this server's VAPID public key (HAP-27)."""

    @customer_portal_ns.doc("vapid_public_key")
    @customer_portal_ns.marshal_with(vapid_public_key_response)
    @customer_portal_ns.response(400, "Push not configured", error_model)
    def get(self):
        """Return the VAPID public key clients pass to PushManager.subscribe().

        Raises:
            ValidationError: If the server has no VAPID key configured
                (`error_code="push.not_configured"`) — a misconfigured
                deployment, not something callers can fix.
        """
        public_key = current_app.config["VAPID_PUBLIC_KEY"]
        if not public_key:
            raise ValidationError(
                "VAPID_PUBLIC_KEY is not configured",
                error_code="push.not_configured",
            )
        return {"public_key": public_key}
