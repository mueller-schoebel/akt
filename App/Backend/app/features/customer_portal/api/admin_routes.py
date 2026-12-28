"""JWT routes for the customer-facing portal's demo calendar clock."""

from datetime import date

from flask_jwt_extended import get_current_user
from flask_restx import Resource

from app.core.config.constants import DEMO_ROLE
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import PermissionError, ValidationError
from app.core.shared.utils.auth import login_required
from app.features.customer_portal.api.api_models import (
    calendar_clock_admin_response,
    customer_portal_admin_ns,
)
from app.features.customer_portal.domain.demo_calendar_clock_service import (
    DemoCalendarClockService,
)
from app.features.membership.auth.domain.user_model import User
from app.features.membership.organization.domain.organization_model import (
    Organization,
)


def _require_calendar_clock_access() -> None:
    """Reject the request unless an admin or demo visitor of the demo org is calling.

    This feature (AC #1: "a date slider in demo orgs") is only meant for
    presenting demos on the shared, singleton demo org — allowing it on a
    real org would silently desync that org's live public calendar from
    the real date with no way for anyone to notice server-side.

    The principal is checked first, so tokens without an organization
    (super admin, customer account) get a 403 as well.

    Raises:
        PermissionError: If the caller is neither an org admin nor a demo
            visitor (`error_code="auth.admin_required"`), or if their org has
            `is_demo=False` (`error_code="calendar.demo_only"`).
    """
    user = get_current_user()
    if not isinstance(user, User) or user.role not in ("admin", DEMO_ROLE):
        raise PermissionError(
            "Admin access required", error_code="auth.admin_required"
        )
    organization = Organization.query.filter_by(id=user.organization_id).first()
    if organization is None or not organization.is_demo:
        raise PermissionError(
            "The calendar-clock override is only available for the demo organization",
            error_code="calendar.demo_only",
        )


@customer_portal_admin_ns.route("/calendar-clock")
class AdminCalendarClock(Resource):
    """Demo-org control of the calendar-clock override (demo visitor or org admin)."""

    @customer_portal_admin_ns.doc("admin_get_calendar_clock", security="jwt")
    @customer_portal_admin_ns.marshal_with(calendar_clock_admin_response)
    @login_required
    def get(self):
        """Return the demo org's current simulated date, or null.

        Raises:
            PermissionError: If the caller may not use the clock, see
                `_require_calendar_clock_access`.
        """
        _require_calendar_clock_access()

        session = get_current_org_session()
        simulated_date = DemoCalendarClockService.get_simulated_date_from_session(
            session
        )
        return {
            "simulated_date": simulated_date.isoformat() if simulated_date else None
        }

    @customer_portal_admin_ns.doc("admin_set_calendar_clock", security="jwt")
    @customer_portal_admin_ns.marshal_with(calendar_clock_admin_response)
    @login_required
    def put(self):
        """Set (or clear) the demo org's simulated date.

        Body: `{"simulated_date": "2026-12-15"}` or `{"simulated_date": null}`
        to reset to the real date.

        Raises:
            PermissionError: If the caller may not use the clock, see
                `_require_calendar_clock_access`.
        """
        _require_calendar_clock_access()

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
