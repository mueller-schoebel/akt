"""Org-admin (JWT) routes for the customer-facing portal's demo calendar clock."""

from datetime import date

from flask_jwt_extended import get_jwt
from flask_restx import Resource

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import PermissionError, ValidationError
from app.core.shared.utils.auth import admin_required
from app.features.customer_portal.api.api_models import (
    calendar_clock_admin_response,
    customer_portal_admin_ns,
)
from app.features.customer_portal.domain.demo_calendar_clock_service import (
    DemoCalendarClockService,
)
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


def _require_demo_org() -> None:
    """Reject the request unless the calling admin's org is the demo org.

    This feature (AC #1: "a date slider in demo orgs") is only meant for
    presenting demos on the shared, singleton demo org — allowing it on a
    real org would silently desync that org's live public calendar from
    the real date with no way for anyone to notice server-side.

    Raises:
        PermissionError: If the calling admin's org has `is_demo=False`
            (`error_code="calendar.demo_only"`).
    """
    organization_id = get_jwt()["organization_id"]
    organization = Organization.query.filter_by(id=organization_id).first()
    if organization is None or not organization.is_demo:
        raise PermissionError(
            "The calendar-clock override is only available for the demo organization",
            error_code="calendar.demo_only",
        )


@customer_portal_admin_ns.route("/calendar-clock")
class AdminCalendarClock(Resource):
    """Org-admin control of the demo calendar-clock override."""

    @customer_portal_admin_ns.doc("admin_get_calendar_clock", security="jwt")
    @customer_portal_admin_ns.marshal_with(calendar_clock_admin_response)
    @admin_required
    def get(self):
        """Return the calling admin's org's current simulated date, or null."""
        session = get_current_org_session()
        simulated_date = DemoCalendarClockService.get_simulated_date_from_session(
            session
        )
        return {
            "simulated_date": simulated_date.isoformat() if simulated_date else None
        }

    @customer_portal_admin_ns.doc("admin_set_calendar_clock", security="jwt")
    @customer_portal_admin_ns.marshal_with(calendar_clock_admin_response)
    @admin_required
    def put(self):
        """Set (or clear) the calling admin's org's simulated date.

        Body: `{"simulated_date": "2026-12-15"}` or `{"simulated_date": null}`
        to reset to the real date.

        Raises:
            PermissionError: If the calling admin's org is not the demo org
                (`error_code="calendar.demo_only"`).
        """
        _require_demo_org()

        payload = customer_portal_admin_ns.payload or {}
        raw_value = payload.get("simulated_date")

        parsed_date: date | None
        if raw_value is None:
            parsed_date = None
        else:
            try:
                parsed_date = date.fromisoformat(raw_value)
            except (TypeError, ValueError) as exc:
                raise ValidationError(
                    f"'{raw_value}' is not a valid ISO date",
                    error_code="calendar.invalid_simulated_date",
                ) from exc

        session = get_current_org_session()
        result = DemoCalendarClockService.set_simulated_date(session, parsed_date)
        return {"simulated_date": result.isoformat() if result else None}
