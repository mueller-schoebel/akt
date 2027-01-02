"""Year Metadata routes for managing year-specific tombola configuration."""

from flask import request
from flask_restx import Namespace, Resource

from app.core.shared.db.org_context import get_current_org_session
from app.core.shared.exceptions import NotFoundError
from app.core.shared.utils.auth import feature_permission_required
from app.features.membership.customer.domain.winning_number_limit import (
    numbers_above_highest,
)
from app.features.tombola.year.api.api_models import (
    year_metadata_create,
    year_metadata_detail_response,
    year_metadata_error_response,
    year_metadata_response,
    year_metadata_update,
)
from app.features.tombola.year.domain.year_metadata_service import YearMetadataService

year_metadata_ns = Namespace("year-metadata", description="Year metadata operations")


@year_metadata_ns.route("/years/<int:year>/metadata", strict_slashes=False)
@year_metadata_ns.param("year", "The year (e.g. 2025)")
class YearMetadataResource(Resource):
    """Year metadata resource for managing metadata for a specific year."""

    @year_metadata_ns.doc("get_year_metadata", security="jwt")
    @year_metadata_ns.response(200, "Success", year_metadata_detail_response)
    @year_metadata_ns.response(404, "Metadata not found")
    @feature_permission_required("draws")
    def get(self, year):
        """Get metadata for a specific year."""
        metadata = YearMetadataService.get_metadata(year)
        if not metadata:
            raise NotFoundError("Metadata for this year not found", error_code="year_metadata.not_found")

        above = numbers_above_highest(get_current_org_session(), metadata)
        return {**metadata.to_dict(), "numbers_above_highest": above}, 200

    @year_metadata_ns.doc("create_year_metadata", security="jwt")
    @year_metadata_ns.expect(year_metadata_create, validate=True)
    @year_metadata_ns.response(201, "Metadata created", year_metadata_response)
    @year_metadata_ns.response(400, "Validation error", year_metadata_error_response)
    @feature_permission_required("draws")
    def post(self, year):
        """Create metadata for a specific year."""
        data = request.json
        metadata = YearMetadataService.create_metadata(year, data)
        return metadata.to_dict(), 201

    @year_metadata_ns.doc("update_year_metadata", security="jwt")
    @year_metadata_ns.expect(year_metadata_update, validate=True)
    @year_metadata_ns.response(200, "Metadata updated", year_metadata_response)
    @year_metadata_ns.response(400, "Validation error", year_metadata_error_response)
    @year_metadata_ns.response(404, "Metadata not found")
    @year_metadata_ns.response(409, "Settings are in use by another request")
    @feature_permission_required("draws")
    def put(self, year):
        """Update metadata for a specific year."""
        data = request.json
        metadata = YearMetadataService.update_metadata(year, data)
        return metadata.to_dict(), 200

    @year_metadata_ns.doc("delete_year_metadata", security="jwt")
    @year_metadata_ns.response(204, "Metadata deleted")
    @year_metadata_ns.response(404, "Metadata not found")
    @feature_permission_required("draws")
    def delete(self, year):
        """Delete metadata for a specific year."""
        YearMetadataService.delete_metadata(year)
        return "", 204
