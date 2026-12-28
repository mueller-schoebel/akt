"""Org-admin analytics dashboard routes (HAP-29, #1097, #1098)."""

from datetime import UTC, datetime

from flask import request
from flask_restx import Namespace, Resource

from app.core.shared.common_models import error_model
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.auth import admin_required
from app.features.membership.organization.api.dashboard_api_models import (
    dashboard_delivery_by_day_response,
    dashboard_progress_response,
    dashboard_stats_response,
)
from app.features.membership.organization.domain.org_analytics_service import (
    OrgAnalyticsService,
)
from app.features.membership.organization.domain.org_delivery_by_day_service import (
    OrgDeliveryByDayService,
)
from app.features.membership.organization.domain.org_progress_service import (
    OrgProgressService,
)

dashboard_ns = Namespace("dashboard", description="Org-admin analytics dashboard")

MIN_YEAR = 2020
MAX_YEAR = 2100


@dashboard_ns.route("/stats")
class DashboardStats(Resource):
    """The org-admin dashboard's aggregate breakdowns."""

    @dashboard_ns.doc("get_dashboard_stats", security="jwt")
    @dashboard_ns.param(
        "year",
        "Scope the fulfillment/delivery-method breakdowns to this year (all years if omitted)",
        type=int,
    )
    @dashboard_ns.response(200, "Success", dashboard_stats_response)
    @dashboard_ns.response(403, "Admin access required", error_model)
    @admin_required
    def get(self):
        """Return the calling org's PWA-registration, fulfillment, and delivery-method breakdowns."""
        year = request.args.get("year", None, type=int)
        session = get_current_org_session()
        return OrgAnalyticsService.get_dashboard_stats(session, year=year), 200


@dashboard_ns.route("/progress")
class DashboardProgress(Resource):
    """The KPI row: how far along the calling org is in one year."""

    @dashboard_ns.doc("get_dashboard_progress", security="jwt")
    @dashboard_ns.param(
        "year", f"Tombola year ({MIN_YEAR}-{MAX_YEAR}); defaults to the current year", type=int
    )
    @dashboard_ns.response(200, "Success", dashboard_progress_response)
    @dashboard_ns.response(400, "Invalid year (dashboard.invalid_year)", error_model)
    @dashboard_ns.response(403, "Admin access required", error_model)
    @admin_required
    def get(self):
        """Return prize, draw, and delivery KPIs of one year (aggregates only)."""
        year = _parse_year(request.args.get("year"))
        session = get_current_org_session()
        return OrgProgressService.get_progress(session, year), 200


@dashboard_ns.route("/delivery-by-day")
class DashboardDeliveryByDay(Resource):
    """The delivery chart: units per Advent door day and assignment status."""

    @dashboard_ns.doc("get_dashboard_delivery_by_day", security="jwt")
    @dashboard_ns.param(
        "year", f"Tombola year ({MIN_YEAR}-{MAX_YEAR}); defaults to the current year", type=int
    )
    @dashboard_ns.response(200, "Success", dashboard_delivery_by_day_response)
    @dashboard_ns.response(400, "Invalid year (dashboard.invalid_year)", error_model)
    @dashboard_ns.response(403, "Admin access required", error_model)
    @admin_required
    def get(self):
        """Return units per door day (1-24) and status of the year's latest draw."""
        year = _parse_year(request.args.get("year"))
        session = get_current_org_session()
        return OrgDeliveryByDayService.get_delivery_by_day(session, year), 200


def _parse_year(raw: str | None) -> int:
    """Parse the ``year`` query parameter; the current year when it is absent.

    Raises:
        ValidationError: ``dashboard.invalid_year`` if the value is not an
            integer between ``MIN_YEAR`` and ``MAX_YEAR``.
    """
    if raw is None:
        return datetime.now(UTC).year
    try:
        year = int(raw)
    except ValueError:
        year = None
    if year is None or not MIN_YEAR <= year <= MAX_YEAR:
        raise ValidationError(
            f"year must be an integer between {MIN_YEAR} and {MAX_YEAR}",
            fields={"year": "invalid"},
            error_code="dashboard.invalid_year",
        )
    return year
