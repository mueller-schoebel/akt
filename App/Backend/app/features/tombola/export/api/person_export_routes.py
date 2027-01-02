"""Per-person GDPR export endpoints (AT-207, Art. 15/20 DSGVO).

Registered on `export_ns` by the import at the bottom of `routes.py`. Each
endpoint is gated by the feature permission of the person's own screen
(`customers` / `donors`), rate limited, and writes one ``export.created``
event (#1084) with ids and counts only, after the payload was built.
"""

import json
from datetime import UTC, datetime
from typing import Any

from flask import Response
from flask_restx import Resource

from app import limiter
from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import feature_permission_required
from app.features.tombola.export.api.export_rate_limit import EXPORT_RATE_LIMIT
from app.features.tombola.export.api.routes import export_ns
from app.features.tombola.export.domain.export_audit import (
    EXPORT_PERSON,
    ExportSize,
    count_person_records,
    log_export_created,
)
from app.features.tombola.export.domain.person_export_service import (
    PersonExportService,
)


def _download(payload: dict[str, Any], subject_type: str, person_id: int) -> Response:
    """Return the payload as a JSON file download and log ``export.created`` (ids only)."""
    filename = f"{subject_type}_{person_id}_export_{datetime.now(UTC):%Y%m%d}.json"
    response = Response(
        json.dumps(payload, ensure_ascii=False, indent=2),
        mimetype="application/json",
    )
    response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.headers["Cache-Control"] = "no-store"
    log_export_created(
        EXPORT_PERSON,
        lambda: ExportSize(count_person_records(payload)),
        subject_type=subject_type,
        subject_id=person_id,
    )
    return response


@export_ns.route("/persons/customers/<int:customer_id>")
@export_ns.param("customer_id", "Customer ID")
class ExportCustomerPersonResource(Resource):
    """Download all data held about one customer (DSGVO Art. 15/20)."""

    @export_ns.doc("export_customer_person_data", security="jwt")
    @export_ns.response(403, "Missing customers permission", error_model)
    @export_ns.response(404, "Customer not found", error_model)
    @export_ns.response(429, "Rate limit exceeded", error_model)
    @feature_permission_required("customers")
    @limiter.limit(EXPORT_RATE_LIMIT)
    def get(self, customer_id: int):
        """Get a JSON file with every personal datum stored about the customer."""
        payload = PersonExportService.export_customer(customer_id)
        return _download(payload, "customer", customer_id)


@export_ns.route("/persons/donors/<int:donator_id>")
@export_ns.param("donator_id", "Donator ID")
class ExportDonorPersonResource(Resource):
    """Download all data held about one donor (DSGVO Art. 15/20)."""

    @export_ns.doc("export_donor_person_data", security="jwt")
    @export_ns.response(403, "Missing donors permission", error_model)
    @export_ns.response(404, "Donator not found", error_model)
    @export_ns.response(429, "Rate limit exceeded", error_model)
    @feature_permission_required("donors")
    @limiter.limit(EXPORT_RATE_LIMIT)
    def get(self, donator_id: int):
        """Get a JSON file with every personal datum stored about the donor."""
        payload = PersonExportService.export_donor(donator_id)
        return _download(payload, "donor", donator_id)
