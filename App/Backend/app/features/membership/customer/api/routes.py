# ruff: noqa: E402
"""Customer routes for managing customers and their winning numbers."""

from datetime import UTC, datetime
from math import ceil
from uuid import UUID

from flask import request
from flask_jwt_extended import get_jwt
from flask_restx import Resource

from app.core.shared.common_models import error_model
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.core.shared.utils.auth import feature_permission_required
from app.core.shared.utils.sorting import validate_sort_params

# Import customer_ns and API models defined in api_models.py
from app.features.membership.customer.api.api_models import (
    customer_create,
    customer_list_response,
    customer_ns,
    customer_response,
    customer_update,
)
from app.features.membership.customer.domain.customer_contact_change_service import (
    CustomerContactChangeService,
)
from app.features.membership.customer.domain.services import (
    CUSTOMER_SORTABLE_FIELDS,
    CustomerService,
)
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_CUSTOMER_CREATED,
    UsageEventService,
)


@customer_ns.route("")
class CustomerList(Resource):
    """Customer collection endpoints."""

    @customer_ns.doc("list_customers", security="jwt")
    @customer_ns.param("page", "Page number", type=int, default=1)
    @customer_ns.param("per_page", "Items per page", type=int, default=50)
    @customer_ns.param(
        "search",
        "Search term (name, phone, email, notes, street, city, postal code)",
        type=str,
    )
    @customer_ns.param("year", "Filter by year (defaults to the current calendar year)", type=int)
    @customer_ns.param(
        "sort_by", "Field to sort by", type=str, enum=list(CUSTOMER_SORTABLE_FIELDS)
    )
    @customer_ns.param("sort_order", "Sort direction", type=str, enum=["asc", "desc"])
    @customer_ns.response(200, "Success", customer_list_response)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def get(self):
        """Get list of all customers with pagination, search, and sort."""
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
        validate_sort_params(sort_by, sort_order, CUSTOMER_SORTABLE_FIELDS)

        customers, total = CustomerService.get_all_customers(
            page=page,
            per_page=per_page,
            search=search,
            year=year,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        total_pages = ceil(total / per_page) if total > 0 else 0

        return {
            "customers": [
                c.to_dict(include_winning_numbers=True, year=year) for c in customers
            ],
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": total_pages,
            "year": year,
        }, 200

    @customer_ns.doc("create_customer", security="jwt")
    @customer_ns.expect(customer_create, validate=True)
    @customer_ns.response(201, "Customer created", customer_response)
    @customer_ns.response(400, "Validation error", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def post(self):
        """Create a new customer."""
        data = customer_ns.payload or {}
        first_name = str(data.get("first_name") or "")
        last_name = str(data.get("last_name") or "")
        customer = CustomerService.create_customer(
            first_name=first_name,
            last_name=last_name,
            email=data.get("email"),
            phone=data.get("phone"),
            street=data.get("street"),
            city=data.get("city"),
            postal_code=data.get("postal_code"),
            notes=data.get("notes"),
            winning_numbers=data.get("winning_numbers"),
        )
        UsageEventService.log(EVENT_CUSTOMER_CREATED, UUID(get_jwt()["organization_id"]))

        return customer.to_dict(include_winning_numbers=True), 201


@customer_ns.route("/<int:customer_id>")
@customer_ns.param("customer_id", "Customer ID")
class CustomerDetail(Resource):
    """Customer detail endpoints."""

    @customer_ns.doc("get_customer", security="jwt")
    @customer_ns.param("year", "Filter winning numbers by year", type=int)
    @customer_ns.response(200, "Success", customer_response)
    @customer_ns.response(404, "Customer not found", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def get(self, customer_id):
        """Get customer by ID."""
        year = request.args.get("year", None, type=int)
        customer = CustomerService.get_customer_by_id(customer_id)
        if not customer:
            raise NotFoundError("Customer not found", error_code="customer.not_found")
        return customer.to_dict(include_winning_numbers=True, year=year), 200

    @customer_ns.doc("update_customer", security="jwt")
    @customer_ns.expect(customer_update, validate=True)
    @customer_ns.response(200, "Customer updated", customer_response)
    @customer_ns.response(404, "Customer not found", error_model)
    @customer_ns.response(400, "Validation error", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def put(self, customer_id):
        """Update customer information."""
        data = customer_ns.payload or {}
        customer = CustomerService.update_customer(
            customer_id=customer_id,
            first_name=data.get("first_name"),
            last_name=data.get("last_name"),
            email=data.get("email"),
            phone=data.get("phone"),
            street=data.get("street"),
            city=data.get("city"),
            postal_code=data.get("postal_code"),
            notes=data.get("notes"),
        )

        return customer.to_dict(include_winning_numbers=True), 200

    @customer_ns.doc("delete_customer", security="jwt", responses={409: ("Busy: repeat", error_model)})
    @customer_ns.response(204, "Customer deleted or anonymized")
    @customer_ns.response(404, "Customer not found", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def delete(self, customer_id):
        """Delete a customer, or anonymize it if it has drawn-year winning numbers (#985)."""
        CustomerService.delete_customer(customer_id, UUID(get_jwt()["organization_id"]))
        return "", 204


@customer_ns.route("/<int:customer_id>/accept-contact-change")
@customer_ns.param("customer_id", "Customer ID")
class CustomerAcceptContactChange(Resource):
    """Accept a customer's pending self-service contact change."""

    @customer_ns.doc("accept_customer_contact_change", security="jwt")
    @customer_ns.response(200, "Change accepted", customer_response)
    @customer_ns.response(404, "Not found", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def post(self, customer_id):
        """Apply the pending contact change and clear it."""
        customer = CustomerContactChangeService.accept_contact_change(customer_id)
        return customer.to_dict(include_winning_numbers=True), 200


@customer_ns.route("/<int:customer_id>/reject-contact-change")
@customer_ns.param("customer_id", "Customer ID")
class CustomerRejectContactChange(Resource):
    """Reject a customer's pending self-service contact change."""

    @customer_ns.doc("reject_customer_contact_change", security="jwt")
    @customer_ns.response(200, "Change rejected", customer_response)
    @customer_ns.response(404, "Not found", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def post(self, customer_id):
        """Discard the pending contact change without applying it."""
        customer = CustomerContactChangeService.reject_contact_change(customer_id)
        return customer.to_dict(include_winning_numbers=True), 200


# Import winning_number_routes to register its endpoints
from app.features.membership.customer.api import (
    deletion_preview_routes,  # noqa: F401
    winning_number_routes,  # noqa: F401
    winning_number_ticket_routes,  # noqa: F401
)
