"""JWT routes for the customer-facing portal's demo calendar clock."""

from datetime import UTC, date, datetime

from flask import request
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
    """Reject the request unless the caller belongs to the demo org.

    In practice only the demo visitor gets through: the principal lookup
    refuses every other user of a demo org before this check runs. The admin
    role is accepted here only so that an admin of a regular org gets the
    specific `calendar.demo_only` error.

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


def _parse_simulated_date(body: object) -> date | None:
    """Read `simulated_date` from the request body.

    Only an explicit null resets the clock. A missing key or an unusable body
    is an error, so a broken request never clears the stored date.

    Args:
        body: The decoded JSON body, or None if there was none.

    Returns:
        A December date of the server's current year (UTC, like
        `CalendarClock`), or None to reset to the real date.

    Raises:
        ValidationError: For any other body or value
            (`error_code="calendar.invalid_simulated_date"`).
    """
    invalid = ValidationError(
        "simulated_date must be null or an ISO date in December of the current year",
        error_code="calendar.invalid_simulated_date",
    )
    if not isinstance(body, dict) or "simulated_date" not in body:
        raise invalid
    raw_value = body["simulated_date"]
    if raw_value is None:
        return None
    if not isinstance(raw_value, str):
        raise invalid
    try:
        parsed = date.fromisoformat(raw_value)
    except ValueError as exc:
        raise invalid from exc
    if (parsed.year, parsed.month) != (datetime.now(UTC).year, 12):
        raise invalid
    return parsed


@customer_portal_admin_ns.route("/calendar-clock")
class AdminCalendarClock(Resource):
    """Demo-org control of the calendar-clock override, used by the demo visitor."""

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
        to reset to the real date. The date must be in December of the
        server's current year.

        Raises:
            PermissionError: If the caller may not use the clock, see
                `_require_calendar_clock_access`.
            ValidationError: If the body is unusable, see
                `_parse_simulated_date`.
        """
        _require_calendar_clock_access()

        parsed_date = _parse_simulated_date(request.get_json(silent=True))

        session = get_current_org_session()
        result = DemoCalendarClockService.set_simulated_date(session, parsed_date)
        return {"simulated_date": result.isoformat() if result else None}
