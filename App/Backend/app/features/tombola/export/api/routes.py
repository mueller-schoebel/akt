"""Export endpoints for generating and downloading tombola exports.

Every successful export writes ``export.created`` (#1084, see ``export_audit``). All
downloads share one request budget per user (``limit_year_exports``).
"""

import zipfile
from io import BytesIO

from flask import send_file
from flask_restx import Namespace, Resource

from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import feature_permission_required
from app.features.membership.organization.domain.current_organization import (
    get_current_organization,
)
from app.features.tombola.export.api.export_rate_limit import limit_year_exports
from app.features.tombola.export.domain.export_audit import (
    EXPORT_DRAW_SHEET,
    EXPORT_DRAWS_ZIP,
    ExportSize,
    log_export_created,
)
from app.features.tombola.export.domain.services import (
    export_draws_to_excel,
    export_single_draw_to_excel,
)

export_ns = Namespace("exports", description="Export endpoints")

XLSX_MIMETYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@export_ns.route("/draws/<int:year>")
@export_ns.param("year", "Tombola year (e.g., 2025)")
class ExportDrawsResource(Resource):
    """Generate exports for a year and return a ZIP file."""

    @export_ns.response(429, "Rate limit exceeded", error_model)
    @feature_permission_required("reports")
    @limit_year_exports
    def get(self, year: int):
        """Get exports for a year as a ZIP file."""
        currency = get_current_organization().currency

        # Sheets and ZIP stay in memory: the Versandliste holds winner names
        # and addresses, and a shared file on disk could be overwritten by
        # another org's concurrent export (AT-372).
        files = export_draws_to_excel(year=year, currency=currency)

        mem = BytesIO()
        with zipfile.ZipFile(mem, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for export_file in files:
                zf.writestr(export_file.filename, export_file.content)
        mem.seek(0)

        response = send_file(
            mem,
            mimetype="application/zip",
            as_attachment=True,
            download_name=f"tombola_{year}_exports.zip",
        )
        # The sheets show the same year from different angles: the records are
        # counted once (largest sheet), not summed; raw rows are summed.
        log_export_created(
            EXPORT_DRAWS_ZIP,
            lambda: ExportSize(
                max(f.record_count for f in files), sum(f.row_count for f in files)
            ),
            year=year,
        )
        return response


@export_ns.route("/draws/<int:year>/types")
@export_ns.param("year", "Tombola year (e.g., 2026)")
class ExportDrawTypesResource(Resource):
    """List available exports for a year."""

    @feature_permission_required("reports")
    def get(self, year: int):
        """Get list of available exports for a year."""
        from flask_babel import gettext

        return [
            {
                "id": "tuerchen",
                "name": gettext("Türchen-Liste"),
                "filename": f"tombola_{year}_tuerchen.xlsx",
            },
            {
                "id": "ordnungsamt_vorher",
                "name": gettext("Ordnungsamt-vorher"),
                "filename": f"tombola_{year}_ordnungsamt_vorher.xlsx",
            },
            {
                "id": "ordnungsamt_nacher",
                "name": gettext("Ordnungsamt-Nacher"),
                "filename": f"tombola_{year}_ordnungsamt_nacher.xlsx",
            },
            {
                "id": "druck_layout",
                "name": gettext("Druck-Layout"),
                "filename": f"tombola_{year}_druck_layout.xlsx",
            },
            {
                "id": "shipping",
                "name": gettext("Versandliste"),
                "filename": f"tombola_{year}_versandliste.xlsx",
            },
        ]


@export_ns.route("/draws/<int:year>/<string:export_type>")
@export_ns.param("year", "Tombola year (e.g., 2026)")
@export_ns.param(
    "export_type",
    "Export type (tuerchen, ordnungsamt_vorher, ordnungsamt_nacher, druck_layout, shipping)",
)
class ExportSingleDrawResource(Resource):
    """Generate and download a single export sheet."""

    @export_ns.response(429, "Rate limit exceeded", error_model)
    @feature_permission_required("reports")
    @limit_year_exports
    def get(self, year: int, export_type: str):
        """Get a single export sheet."""
        currency = get_current_organization().currency

        try:
            export_file = export_single_draw_to_excel(
                year=year, export_type=export_type, currency=currency
            )
        except ValueError as e:
            export_ns.abort(404, str(e))

        response = send_file(
            export_file.stream(),
            mimetype=XLSX_MIMETYPE,
            as_attachment=True,
            download_name=export_file.filename,
        )
        log_export_created(
            EXPORT_DRAW_SHEET,
            lambda: ExportSize(export_file.record_count, export_file.row_count),
            year=year,
            variant=export_type,
        )
        return response


# Print-shop (#1084 split) and per-person GDPR export routes (AT-207) register on
# `export_ns`; imported last because those modules import `export_ns` from here.
from app.features.tombola.export.api import (  # noqa: E402, F401
    person_export_routes,
    print_shop_routes,
)
