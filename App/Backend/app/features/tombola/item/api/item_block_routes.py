"""API endpoints for managing item block assignments using Flask-RESTX."""

from flask_restx import Resource

from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import feature_permission_required
from app.features.tombola.item.api.item_api_models import block_assignment_create
from app.features.tombola.item.api.item_routes import item_ns
from app.features.tombola.item.domain.item_service import ItemService


@item_ns.route("/<int:item_id>/blocks")
@item_ns.param("item_id", "Item ID")
class ItemBlockAssignmentList(Resource):
    """Block assignment endpoints for a specific item."""

    @item_ns.doc("add_block_assignment", security="jwt")
    @item_ns.expect(block_assignment_create, validate=True)
    @item_ns.response(201, "Block assignment created")
    @item_ns.response(400, "Validation error", error_model)
    @item_ns.response(404, "Item not found", error_model)
    @item_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def post(self, item_id):
        """Add a block assignment to an item."""
        data = item_ns.payload or {}
        block_id = int(data.get("block_id") or 0)
        quantity = int(data.get("quantity") or 0)
        assignment = ItemService.add_block_assignment(
            item_id=item_id,
            block_id=block_id,
            quantity=quantity,
        )

        return assignment.to_dict(include_item=False, include_block=True), 201


@item_ns.route("/blocks/<int:assignment_id>")
@item_ns.param("assignment_id", "Block Assignment ID")
class ItemBlockAssignmentDetail(Resource):
    """Block assignment detail endpoints."""

    @item_ns.doc("remove_block_assignment", security="jwt")
    @item_ns.response(204, "Block assignment removed")
    @item_ns.response(404, "Assignment not found", error_model)
    @item_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def delete(self, assignment_id):
        """Remove a block assignment."""
        ItemService.remove_block_assignment(assignment_id)
        return "", 204
