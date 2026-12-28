"""Block routes for managing blocks."""

from math import ceil

from flask import request
from flask_restx import Namespace, Resource

from app.core.shared.common_models import error_model
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.core.shared.utils.auth import feature_permission_required
from app.core.shared.utils.sorting import validate_sort_params
from app.features.tombola.item.api.block_api_models import (
    block_create,
    block_list_response,
    block_response,
    block_update,
)
from app.features.tombola.item.domain.block_service import (
    BLOCK_SORTABLE_FIELDS,
    BlockService,
)

block_ns = Namespace("blocks", description="Block management operations")


@block_ns.route("")
class BlockList(Resource):
    """Block collection endpoints."""

    @block_ns.doc("list_blocks", security="jwt")
    @block_ns.param("page", "Page number", type=int, default=1)
    @block_ns.param("per_page", "Items per page", type=int, default=50)
    @block_ns.param("search", "Search term (block name)", type=str)
    @block_ns.param(
        "sort_by", "Field to sort by", type=str, enum=list(BLOCK_SORTABLE_FIELDS)
    )
    @block_ns.param("sort_order", "Sort direction", type=str, enum=["asc", "desc"])
    @block_ns.response(200, "Success", block_list_response)
    @block_ns.response(400, "Invalid pagination/sort parameters", error_model)
    @block_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def get(self):
        """Get list of all blocks with pagination, search, and sort."""
        page = request.args.get("page", 1, type=int)
        per_page = request.args.get("per_page", 50, type=int)
        search = request.args.get("search", None, type=str)
        sort_by = request.args.get("sort_by", None, type=str)
        sort_order = request.args.get("sort_order", None, type=str)

        if page < 1:
            raise ValidationError("Page must be >= 1", error_code="pagination.invalid_page")
        if per_page < 1 or per_page > 100:
            raise ValidationError(
                "Per page must be between 1 and 100",
                error_code="pagination.invalid_per_page",
            )
        validate_sort_params(sort_by, sort_order, BLOCK_SORTABLE_FIELDS)

        blocks, total = BlockService.get_all_blocks(
            page=page, per_page=per_page, search=search, sort_by=sort_by, sort_order=sort_order
        )
        total_pages = ceil(total / per_page) if total > 0 else 0

        return {
            "blocks": [block.to_dict(include_items=False) for block in blocks],
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
        }, 200

    @block_ns.doc("create_block", security="jwt")
    @block_ns.expect(block_create, validate=True)
    @block_ns.response(201, "Block created", block_response)
    @block_ns.response(400, "Validation error", error_model)
    @block_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def post(self):
        """Create a new block."""
        data = block_ns.payload or {}
        name = str(data.get("name") or "")
        start_day = data.get("start_day", 1)
        end_day = data.get("end_day", 24)
        block = BlockService.create_block(
            name=name,
            start_day=start_day,
            end_day=end_day,
            notes=data.get("notes"),
        )

        return block.to_dict(include_items=False), 201


@block_ns.route("/<int:block_id>")
@block_ns.param("block_id", "Block ID")
class BlockDetail(Resource):
    """Block detail endpoints."""

    @block_ns.doc("get_block", security="jwt")
    @block_ns.response(200, "Success", block_response)
    @block_ns.response(404, "Block not found", error_model)
    @block_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def get(self, block_id):
        """Get block by ID."""
        block = BlockService.get_block_by_id(block_id)
        if not block:
            raise NotFoundError(f"Block with ID {block_id} not found", error_code="block.not_found")
        return block.to_dict(include_items=True), 200

    @block_ns.doc("update_block", security="jwt")
    @block_ns.expect(block_update, validate=True)
    @block_ns.response(200, "Block updated", block_response)
    @block_ns.response(404, "Block not found", error_model)
    @block_ns.response(400, "Validation error", error_model)
    @block_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def put(self, block_id):
        """Update an existing block."""
        data = block_ns.payload or {}
        block = BlockService.update_block(
            block_id=block_id,
            name=data.get("name"),
            start_day=data.get("start_day"),
            end_day=data.get("end_day"),
            notes=data.get("notes"),
        )

        return block.to_dict(include_items=True), 200

    @block_ns.doc("delete_block", security="jwt")
    @block_ns.response(204, "Block deleted")
    @block_ns.response(404, "Block not found", error_model)
    @block_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def delete(self, block_id):
        """Delete a block and all its item assignments."""
        BlockService.delete_block(block_id)
        return "", 204
