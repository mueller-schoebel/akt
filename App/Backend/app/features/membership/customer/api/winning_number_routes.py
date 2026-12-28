"""API routes for customer winning numbers management using Flask-RESTX."""

from flask import request
from flask_restx import Resource

from app.core.shared.common_models import error_model
from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import NotFoundError, ValidationError
from app.core.shared.utils.auth import feature_permission_required
from app.features.membership.customer.api.api_models import (
    customer_ns,
    customer_response,
    winning_number_bulk_generate_request,
    winning_number_bulk_generate_response,
    winning_number_model,
    winning_number_response,
)
from app.features.membership.customer.domain.services import CustomerService
from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
    WinningNumberBulkGenerationService,
)
from app.features.membership.organization.domain.current_organization import (
    require_pwa_enabled,
)


@customer_ns.route("/<int:customer_id>/winning-numbers")
@customer_ns.param("customer_id", "Customer ID")
class CustomerWinningNumbers(Resource):
    """Endpoints for managing customer winning numbers."""

    @customer_ns.doc("add_winning_number", security="jwt")
    @customer_ns.expect(winning_number_model, validate=True)
    @customer_ns.response(201, "Winning number added", winning_number_response)
    @customer_ns.response(400, "Validation error", error_model)
    @customer_ns.response(404, "Customer not found", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def post(self, customer_id):
        """Add a winning number to a customer."""
        data = customer_ns.payload or {}
        number = int(data.get("number") or 0)
        year = int(data.get("year") or 0)
        winning_number = CustomerService.add_winning_number(
            customer_id=customer_id,
            number=number,
            year=year,
        )
        return winning_number.to_dict(), 201


@customer_ns.route("/winning-numbers/bulk")
class WinningNumberBulkGenerate(Resource):
    """Bulk-generate blank winning numbers, before any customer is linked."""

    @customer_ns.doc("bulk_generate_winning_numbers", security="jwt")
    @customer_ns.expect(winning_number_bulk_generate_request, validate=True)
    @customer_ns.response(
        201, "Winning numbers created", winning_number_bulk_generate_response
    )
    @customer_ns.response(400, "Validation error", error_model)
    @customer_ns.response(403, "PWA disabled for this organization", error_model)
    @customer_ns.response(409, "Already generated for this year", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def post(self):
        """Bulk-generate `count` blank ticket numbers (1..count) for a year.

        Blank tickets exist to be printed with a claim QR code, so this is
        refused while the organization's PWA is disabled (AT-235).
        """
        require_pwa_enabled()
        data = customer_ns.payload or {}
        year = int(data["year"])
        count = int(data["count"])

        session = get_current_org_session()
        rows = WinningNumberBulkGenerationService.generate_blank_numbers(
            session, year=year, count=count
        )
        return {"created": len(rows)}, 201


@customer_ns.route("/winning-numbers/<int:winning_number_id>")
@customer_ns.param("winning_number_id", "Winning number ID")
class WinningNumberDetail(Resource):
    """Endpoints for individual winning number operations."""

    @customer_ns.doc("remove_winning_number", security="jwt")
    @customer_ns.response(204, "Winning number removed")
    @customer_ns.response(404, "Winning number not found", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def delete(self, winning_number_id):
        """Remove a winning number from a customer."""
        CustomerService.remove_winning_number(winning_number_id)
        return "", 204


@customer_ns.route("/winning-numbers/year/<int:year>")
@customer_ns.param("year", "Year")
class WinningNumbersByYear(Resource):
    """Endpoints for querying winning numbers by year."""

    @customer_ns.doc("get_winning_numbers_by_year", security="jwt")
    @customer_ns.response(200, "Success", [winning_number_response])
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def get(self, year):
        """Get all winning numbers for a specific year."""
        winning_numbers = CustomerService.get_winning_numbers_by_year(year)
        return [wn.to_dict(include_customer=True) for wn in winning_numbers], 200


@customer_ns.route("/winning-numbers/search")
class WinningNumberSearch(Resource):
    """Endpoints for searching customers by winning number."""

    @customer_ns.doc("find_customer_by_winning_number", security="jwt")
    @customer_ns.param("number", "Winning number", type=int, required=True)
    @customer_ns.param("year", "Year", type=int, required=True)
    @customer_ns.response(200, "Success", customer_response)
    @customer_ns.response(404, "Customer not found", error_model)
    @customer_ns.response(400, "Missing parameters", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers")
    def get(self):
        """Find customer by winning number and year."""
        number = request.args.get("number", type=int)
        year = request.args.get("year", type=int)

        if number is None or year is None:
            raise ValidationError("Both 'number' and 'year' parameters are required", error_code="winning_number.params_required")

        customer = CustomerService.get_customer_by_winning_number(number, year)
        if not customer:
            raise NotFoundError("No customer found with this winning number", error_code="winning_number.customer_not_found")

        return customer.to_dict(include_winning_numbers=True), 200
