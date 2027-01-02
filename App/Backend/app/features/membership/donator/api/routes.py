"""Donator routes for managing donors and their donated items."""

from math import ceil
from uuid import UUID

from flask import request
from flask_jwt_extended import get_jwt
from flask_restx import Namespace, Resource, marshal

from app.core.shared.exceptions import NotFoundError, ValidationError
from app.core.shared.utils.auth import feature_permission_required
from app.core.shared.utils.feature_permission import has_write_permission
from app.core.shared.utils.sorting import validate_sort_params
from app.features.membership.donator.api.api_models import (
    donator_create,
    donator_detail_response,
    donator_list_response,
    donator_response,
    donator_update,
    donator_update_response,
)
from app.features.membership.donator.domain.services import (
    DONATOR_SORTABLE_FIELDS,
    DonatorService,
)
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_DONATOR_CREATED,
    UsageEventService,
)
from app.features.tombola.item.domain.donator_single_day import (
    count_removable_assignments,
)

donator_ns = Namespace("donators", description="Donator operations")


@donator_ns.route("/", strict_slashes=False)
class DonatorList(Resource):
    """Donator list endpoint for retrieving and creating donators."""

    @donator_ns.doc("list_donators", security="jwt")
    @donator_ns.param("page", "Page number", type=int, default=1)
    @donator_ns.param("per_page", "Items per page", type=int, default=50)
    @donator_ns.param(
        "search",
        "Search term (name, street, city, postal code, phone, email)",
        type=str,
    )
    @donator_ns.param(
        "sort_by", "Field to sort by", type=str, enum=list(DONATOR_SORTABLE_FIELDS)
    )
    @donator_ns.param("sort_order", "Sort direction", type=str, enum=["asc", "desc"])
    @donator_ns.marshal_with(donator_list_response)
    @feature_permission_required("donors")
    def get(self):
        """List all donators with pagination, search, and sort."""
        page = request.args.get("page", 1, type=int)
        per_page = request.args.get("per_page", 50, type=int)
        search = request.args.get("search", None, type=str)
        sort_by = request.args.get("sort_by", None, type=str)
        sort_order = request.args.get("sort_order", None, type=str)

        # Validate pagination parameters
        if page < 1:
            raise ValidationError("Page must be >= 1", error_code="pagination.invalid_page")
        if per_page < 1 or per_page > 100:
            raise ValidationError("Per page must be between 1 and 100", error_code="pagination.invalid_per_page")
        validate_sort_params(sort_by, sort_order, DONATOR_SORTABLE_FIELDS)

        donators, total = DonatorService.get_all_donators(
            page=page, per_page=per_page, search=search, sort_by=sort_by, sort_order=sort_order
        )

        total_pages = ceil(total / per_page) if total > 0 else 0

        return {
            "donators": donators,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
        }

    def options(self):
        """Handle OPTIONS request for CORS preflight."""
        return {}, 200

    @donator_ns.doc("create_donator")
    @donator_ns.expect(donator_create, validate=True)
    @donator_ns.marshal_with(donator_response, code=201)
    @feature_permission_required("donors")
    def post(self):
        """Create a new donator."""
        data = request.json or {}
        donator = DonatorService.create_donator(**data)
        UsageEventService.log(EVENT_DONATOR_CREATED, UUID(get_jwt()["organization_id"]))
        return donator, 201


@donator_ns.route("/<int:donator_id>", strict_slashes=False)
@donator_ns.param("donator_id", "The donator identifier")
class Donator(Resource):
    """Donator detail endpoint for retrieving and managing individual donators."""

    @donator_ns.doc("get_donator")
    @donator_ns.marshal_with(donator_detail_response)
    @feature_permission_required("donors")
    def get(self, donator_id):
        """Get a donator by ID."""
        donator = DonatorService.get_donator(donator_id)
        if not donator:
            raise NotFoundError("Donator not found", error_code="donator.not_found")
        return {
            **marshal(donator, donator_response),
            "removable_block_assignments": count_removable_assignments(donator_id),
        }

    def options(self, donator_id):
        """Handle OPTIONS request for CORS preflight."""
        return {}, 200

    @donator_ns.doc("update_donator")
    @donator_ns.expect(donator_update, validate=True)
    @donator_ns.marshal_with(donator_update_response)
    @feature_permission_required("donors")
    def put(self, donator_id):
        """Update a donator."""
        data = request.json or {}
        updated_data = {k: v for k, v in data.items() if v is not None}
        updated_data["can_edit_items"] = has_write_permission("items")  # never from the body
        donator, removed = DonatorService.update_donator(donator_id, **updated_data)
        return {**marshal(donator, donator_response), "removed_block_assignments": removed}

    @donator_ns.doc("delete_donator")
    @donator_ns.response(204, "Donator deleted")
    @donator_ns.response(409, "Donator still has items")
    @feature_permission_required("donors")
    def delete(self, donator_id):
        """Delete a donator."""
        DonatorService.delete_donator(donator_id)
        return "", 204


# Import logo_routes to register its endpoints on donator_ns
from app.features.membership.donator.api import logo_routes  # noqa: F401, E402
