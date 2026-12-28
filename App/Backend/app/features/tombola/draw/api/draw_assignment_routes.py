"""Draw Assignment routes for managing individual prize assignments."""

from flask import request
from flask_restx import Namespace, Resource, fields

from app.core.shared.common_models import api, error_model
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.utils.auth import feature_permission_required
from app.features.tombola.draw.domain.draw_assignment_service import (
    DrawAssignmentService,
)

draw_assignment_ns = Namespace(
    "draw-assignments", description="Draw assignment management operations"
)


# API Models for draw assignment updates
draw_assignment_update_model = api.model(
    "DrawAssignmentUpdate",
    {
        "notes": fields.String(
            required=False, description="Notes about this assignment"
        ),
        "status": fields.String(
            required=False,
            description="Assignment status: offen, verteilt, problem",
            enum=["offen", "verteilt", "problem"],
        ),
        "delivery_method": fields.String(
            required=False,
            description="Delivery method: Versand, Abholung, or custom value",
        ),
    },
)


@draw_assignment_ns.route("/<int:assignment_id>")
@draw_assignment_ns.param("assignment_id", "Draw assignment ID")
class DrawAssignmentResource(Resource):
    """Endpoint to update a specific draw assignment."""

    @draw_assignment_ns.doc(
        "update_assignment",
        security="jwt",
        description="Update notes, status, or delivery method of a draw assignment.",
    )
    @draw_assignment_ns.expect(draw_assignment_update_model, validate=True)
    @draw_assignment_ns.response(200, "Assignment updated successfully")
    @draw_assignment_ns.response(400, "Invalid request", error_model)
    @draw_assignment_ns.response(401, "Unauthorized", error_model)
    @draw_assignment_ns.response(404, "Assignment not found", error_model)
    @feature_permission_required("draws")
    def patch(self, assignment_id: int):
        """Update a draw assignment's details."""
        session = get_current_org_session()
        assignment = DrawAssignmentService.update_assignment(
            session, assignment_id, request.get_json() or {}
        )
        return assignment.to_dict(), 200


@draw_assignment_ns.route("/<int:assignment_id>/accept-change")
@draw_assignment_ns.param("assignment_id", "Draw assignment ID")
class DrawAssignmentAcceptChange(Resource):
    """Endpoint to accept a customer's pending delivery/address change (HAP-24)."""

    @draw_assignment_ns.doc(
        "accept_assignment_change",
        security="jwt",
        description="Apply the assignment's pending_change_request and clear it.",
    )
    @draw_assignment_ns.response(200, "Change accepted")
    @draw_assignment_ns.response(400, "No pending change", error_model)
    @draw_assignment_ns.response(404, "Assignment not found", error_model)
    @feature_permission_required("draws")
    def post(self, assignment_id: int):
        """Accept and apply the assignment's pending change request."""
        session = get_current_org_session()
        assignment = DrawAssignmentService.accept_pending_change(session, assignment_id)
        return assignment.to_dict(), 200


@draw_assignment_ns.route("/<int:assignment_id>/reject-change")
@draw_assignment_ns.param("assignment_id", "Draw assignment ID")
class DrawAssignmentRejectChange(Resource):
    """Endpoint to reject a customer's pending delivery/address change (HAP-24)."""

    @draw_assignment_ns.doc(
        "reject_assignment_change",
        security="jwt",
        description="Discard the assignment's pending_change_request without applying it.",
    )
    @draw_assignment_ns.response(200, "Change rejected")
    @draw_assignment_ns.response(400, "No pending change", error_model)
    @draw_assignment_ns.response(404, "Assignment not found", error_model)
    @feature_permission_required("draws")
    def post(self, assignment_id: int):
        """Reject the assignment's pending change request."""
        session = get_current_org_session()
        assignment = DrawAssignmentService.reject_pending_change(session, assignment_id)
        return assignment.to_dict(), 200
