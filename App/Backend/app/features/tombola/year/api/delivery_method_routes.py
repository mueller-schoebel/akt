"""DeliveryMethod API routes for managing delivery methods."""

from flask import request
from flask_restx import Namespace, Resource, fields

from app.core.shared.utils.auth import feature_permission_required
from app.features.tombola.year.domain.delivery_method_service import (
    DeliveryMethodService,
)

delivery_method_ns = Namespace(
    "delivery-methods", description="Delivery method management operations"
)

# API Models
delivery_method_model = delivery_method_ns.model(
    "DeliveryMethod",
    {
        "id": fields.Integer(description="Delivery method ID"),
        "year": fields.Integer(description="Tombola year"),
        "name": fields.String(required=True, description="Name of the delivery method"),
        "is_default": fields.Boolean(description="Whether this is a default method"),
        "created_at": fields.String(description="Creation timestamp"),
    },
)

delivery_method_create_model = delivery_method_ns.model(
    "DeliveryMethodCreate",
    {"name": fields.String(required=True, description="Name of the delivery method")},
)


@delivery_method_ns.route("/<int:year>")
class DeliveryMethodList(Resource):
    """Get all delivery methods for a year."""

    @delivery_method_ns.doc("get_delivery_methods")
    @delivery_method_ns.marshal_list_with(delivery_method_model)
    @feature_permission_required("draws")
    def get(self, year):
        """Get all delivery methods for a specific year."""
        return DeliveryMethodService.get_all_for_year(year)


@delivery_method_ns.route("/<int:year>/custom")
class DeliveryMethodCreate(Resource):
    """Create a custom delivery method."""

    @delivery_method_ns.doc("create_custom_delivery_method")
    @delivery_method_ns.expect(delivery_method_create_model)
    @delivery_method_ns.marshal_with(delivery_method_model, code=201)
    @feature_permission_required("draws")
    def post(self, year):
        """Create a new custom delivery method for a year."""
        data = request.json or {}
        name = str(data.get("name") or "")

        return DeliveryMethodService.create_custom_method(year, name), 201


@delivery_method_ns.route("/custom/<int:method_id>")
class DeliveryMethodDetail(Resource):
    """Delete a custom delivery method."""

    @delivery_method_ns.doc("delete_custom_delivery_method")
    @delivery_method_ns.response(204, "Delivery method deleted")
    @feature_permission_required("draws")
    def delete(self, method_id):
        """Delete a custom delivery method."""
        DeliveryMethodService.delete_custom_method(method_id)
        return "", 204
