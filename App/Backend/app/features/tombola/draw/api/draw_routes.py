"""Draw routes for managing tombola draw/raffle operations."""

from uuid import UUID

from flask import request
from flask_jwt_extended import get_jwt
from flask_restx import Namespace, Resource

from app.core.shared.common_models import error_model
from app.core.shared.exceptions import NotFoundError
from app.core.shared.utils.auth import feature_permission_required
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_DRAW_STARTED,
    UsageEventService,
)
from app.features.tombola.draw.api.api_models import (
    draw_list_model,
    draw_request_model,
    draw_result_model,
)
from app.features.tombola.draw.domain.draw_service import get_draw_service

draw_ns = Namespace("draws", description="Draw/Raffle management operations")


@draw_ns.route("/<int:year>")
@draw_ns.param("year", "Tombola year (e.g., 2025)")
class DrawResource(Resource):
    """Draw execution endpoint for a specific year."""

    @draw_ns.doc(
        "execute_draw",
        security="jwt",
        description="Execute tombola draw for specified year.",
    )
    @draw_ns.expect(draw_request_model, validate=False)
    @draw_ns.response(201, "Draw executed successfully", draw_result_model)
    @draw_ns.response(400, "Invalid request or missing data", error_model)
    @draw_ns.response(401, "Unauthorized", error_model)
    @draw_ns.response(
        409, "Draw already exists (use force=true to re-run)", error_model
    )
    @feature_permission_required("draws")
    def post(self, year: int):
        """Execute tombola draw for the specified year."""
        data = request.get_json() or {}
        force = data.get("force", False)

        draw_service = get_draw_service()
        result = draw_service.run_draw(year=year, force=force)
        UsageEventService.log(EVENT_DRAW_STARTED, UUID(get_jwt()["organization_id"]), year=year)
        return result, 201


@draw_ns.route("/<int:year>/latest")
@draw_ns.param("year", "Tombola year (e.g., 2025)")
class LatestDrawResource(Resource):
    """Endpoint to retrieve latest draw result for a year."""

    @draw_ns.doc(
        "get_latest_draw",
        security="jwt",
        description="Get the most recent draw result for specified year.",
    )
    @draw_ns.response(200, "Success", draw_result_model)
    @draw_ns.response(401, "Unauthorized", error_model)
    @draw_ns.response(404, "No draw found for this year", error_model)
    @feature_permission_required("draws")
    def get(self, year: int):
        """Get the latest draw result for the specified year."""
        draw_service = get_draw_service()
        result = draw_service.get_latest_draw(year)

        if result is None:
            raise NotFoundError(f"No draw found for year {year}", error_code="draw.not_found")

        return result, 200


@draw_ns.route("/<int:year>/all")
@draw_ns.param("year", "Tombola year (e.g., 2025)")
class AllDrawsResource(Resource):
    """Endpoint to retrieve all draw results for a year."""

    @draw_ns.doc(
        "get_all_draws",
        security="jwt",
        description="Get all draw results for specified year (ordered by date, newest first).",
    )
    @draw_ns.response(200, "Success", draw_list_model)
    @draw_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("draws")
    def get(self, year: int):
        """Get all draw results for the specified year."""
        draw_service = get_draw_service()
        results = draw_service.get_all_draws(year)
        return {"draws": results, "total": len(results)}, 200


@draw_ns.route("/id/<int:draw_id>")
@draw_ns.param("draw_id", "Draw result ID")
class DrawByIdResource(Resource):
    """Endpoint to retrieve a specific draw by ID."""

    @draw_ns.doc(
        "get_draw_by_id",
        security="jwt",
        description="Get a specific draw result by ID.",
    )
    @draw_ns.response(200, "Success", draw_result_model)
    @draw_ns.response(401, "Unauthorized", error_model)
    @draw_ns.response(404, "Draw not found", error_model)
    @feature_permission_required("draws")
    def get(self, draw_id: int):
        """Get a specific draw result by ID."""
        draw_service = get_draw_service()
        result = draw_service.get_draw_by_id(draw_id)
        return result, 200
