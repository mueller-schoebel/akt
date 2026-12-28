# ruff: noqa: E402
"""Item routes for managing items and their block assignments."""

from datetime import UTC, datetime
from math import ceil
from uuid import UUID

from flask import request
from flask_jwt_extended import get_jwt
from flask_restx import Namespace, Resource

from app.core.shared.common_models import error_model
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.core.shared.utils.auth import feature_permission_required
from app.core.shared.utils.sorting import validate_sort_params
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_ITEM_CREATED,
    UsageEventService,
)
from app.features.tombola.item.api.item_api_models import (
    item_create,
    item_list_response,
    item_response,
    item_update,
)
from app.features.tombola.item.domain.item_queries import ITEM_SORTABLE_FIELDS
from app.features.tombola.item.domain.item_service import ItemService

item_ns = Namespace("items", description="Item management operations")


@item_ns.route("")
class ItemList(Resource):
    """Item collection endpoints."""

    @item_ns.doc("list_items", security="jwt")
    @item_ns.param("page", "Page number", type=int, default=1)
    @item_ns.param("per_page", "Items per page", type=int, default=50)
    @item_ns.param("search", "Search term (item name)", type=str)
    @item_ns.param("year", "Filter by year (defaults to the current calendar year)", type=int)
    @item_ns.param("sort_by", "Field to sort by", type=str, enum=list(ITEM_SORTABLE_FIELDS))
    @item_ns.param("sort_order", "Sort direction", type=str, enum=["asc", "desc"])
    @item_ns.response(200, "Success", item_list_response)
    @item_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def get(self):
        """Get list of all items with pagination, search, year filter, and sort."""
        page = request.args.get("page", 1, type=int)
        per_page = request.args.get("per_page", 50, type=int)
        search = request.args.get("search", None, type=str)
        year = request.args.get("year", None, type=int)
        sort_by = request.args.get("sort_by", None, type=str)
        sort_order = request.args.get("sort_order", None, type=str)

        if year is None:
            year = datetime.now(UTC).year

        if page < 1:
            raise ValidationError("Page must be >= 1", error_code="pagination.invalid_page")
        if per_page < 1 or per_page > 100:
            raise ValidationError("Per page must be between 1 and 100", error_code="pagination.invalid_per_page")
        validate_sort_params(sort_by, sort_order, ITEM_SORTABLE_FIELDS)

        items, total = ItemService.get_all_items(
            year=year,
            page=page,
            per_page=per_page,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        total_pages = ceil(total / per_page) if total > 0 else 0

        return {
            "items": [
                item.to_dict(include_donator=True, include_blocks=True)
                for item in items
            ],
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
            "year": year,
        }, 200

    @item_ns.doc("create_item", security="jwt")
    @item_ns.expect(item_create, validate=True)
    @item_ns.response(201, "Item created", item_response)
    @item_ns.response(400, "Validation error", error_model)
    @item_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def post(self):
        """Create a new item."""
        data = item_ns.payload or {}
        name = str(data.get("name") or "")
        quantity = int(data.get("quantity") or 0)
        donator_id = int(data.get("donator_id") or 0)
        unit_price = float(data.get("unit_price") or 0.0)
        item = ItemService.create_item(
            name=name,
            quantity=quantity,
            donator_id=donator_id,
            unit_price=unit_price,
            raffle_start_day=data.get("raffle_start_day", 1),
            raffle_end_day=data.get("raffle_end_day", 24),
            year=data.get("year"),
            notes=data.get("notes"),
            block_assignments=data.get("block_assignments"),
            raffle_as_single_block=bool(data.get("raffle_as_single_block", False)),
        )
        UsageEventService.log(EVENT_ITEM_CREATED, UUID(get_jwt()["organization_id"]), year=item.year)

        return item.to_dict(include_donator=True, include_blocks=True), 201


@item_ns.route("/<int:item_id>")
@item_ns.param("item_id", "Item ID")
class ItemDetail(Resource):
    """Item detail endpoints."""

    @item_ns.doc("get_item", security="jwt")
    @item_ns.response(200, "Success", item_response)
    @item_ns.response(404, "Item not found", error_model)
    @item_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def get(self, item_id):
        """Get item by ID."""
        item = ItemService.get_item_by_id(item_id)
        if not item:
            raise NotFoundError("Item not found", error_code="item.not_found")

        return item.to_dict(include_donator=True, include_blocks=True), 200

    @item_ns.doc("update_item", security="jwt")
    @item_ns.expect(item_update, validate=False)
    @item_ns.response(200, "Item updated", item_response)
    @item_ns.response(404, "Item not found", error_model)
    @item_ns.response(400, "Validation error", error_model)
    @item_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def put(self, item_id):
        """Update an existing item."""
        data = item_ns.payload or {}
        item = ItemService.update_item(
            item_id=item_id,
            name=data.get("name"),
            quantity=data.get("quantity"),
            donator_id=data.get("donator_id"),
            raffle_start_day=data.get("raffle_start_day"),
            raffle_end_day=data.get("raffle_end_day"),
            unit_price=data.get("unit_price"),
            notes=data.get("notes"),
            block_assignments=data.get("block_assignments"),
            raffle_as_single_block=data.get("raffle_as_single_block"),
        )

        return item.to_dict(include_donator=True, include_blocks=True), 200

    @item_ns.doc("delete_item", security="jwt")
    @item_ns.response(204, "Item deleted")
    @item_ns.response(404, "Item not found", error_model)
    @item_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def delete(self, item_id):
        """Delete an item and all its block assignments."""
        ItemService.delete_item(item_id)
        return "", 204


@item_ns.route("/donator/<int:donator_id>")
@item_ns.param("donator_id", "Donator ID")
class ItemsByDonator(Resource):
    """Get items by donator."""

    @item_ns.doc("get_items_by_donator", security="jwt")
    @item_ns.param("year", "Filter by year (defaults to current year)", type=int)
    @item_ns.response(200, "Success")
    @item_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("items")
    def get(self, donator_id):
        """Get all items for a specific donator."""
        year = request.args.get("year", None, type=int)

        items = ItemService.get_items_by_donator(donator_id, year)

        return {
            "items": [
                item.to_dict(include_donator=False, include_blocks=True)
                for item in items
            ],
            "total": len(items),
            "donator_id": donator_id,
            "year": year or datetime.now(UTC).year,
        }, 200


# Import item_block_routes to register its endpoints
from app.features.tombola.item.api import item_block_routes  # noqa: F401
