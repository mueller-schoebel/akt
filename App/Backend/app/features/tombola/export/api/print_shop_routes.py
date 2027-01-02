"""Print-shop export endpoints: the claim-secret sheet and the QR-code ZIP.

Split out of `routes.py` for the 200-line convention; registered on
`export_ns` by the import at the bottom of `routes.py`. Both need
`customers:write` on top of `reports`: every row and every QR code carries a
ticket's claim secret.
"""

import zipfile
from io import BytesIO

from flask import send_file
from flask_restx import Resource

from app.core.shared.common_models import error_model
from app.core.shared.exceptions import NotFoundError
from app.core.shared.utils.auth import feature_permission_required
from app.core.shared.utils.http_cache import no_store
from app.features.membership.customer.domain.winning_number_service import (
    WinningNumberService,
)
from app.features.membership.organization.domain.current_organization import (
    require_pwa_enabled,
)
from app.features.tombola.export.api.export_rate_limit import limit_year_exports
from app.features.tombola.export.api.routes import XLSX_MIMETYPE, export_ns
from app.features.tombola.export.domain.claim_url import (
    build_claim_url,
    require_public_base_url,
)
from app.features.tombola.export.domain.export_audit import (
    EXPORT_PRINT_SHOP,
    EXPORT_PRINT_SHOP_QR_ZIP,
    ExportSize,
    log_export_created,
)
from app.features.tombola.export.domain.qr_image import render_qr_png_bytes
from app.features.tombola.export.domain.services import export_print_shop_to_excel


@export_ns.route("/print-shop/<int:year>")
@export_ns.param("year", "Tombola year (e.g., 2026)")
class ExportPrintShopResource(Resource):
    """Generate and download the print-shop export (winning number, claim_secret, QR URL).

    Needs `customers:write` on top of `reports`: the sheet hands out every
    ticket's claim secret, and holding one lets anyone claim a still-blank
    ticket in the CustomerPWA.
    """

    @export_ns.response(429, "Rate limit exceeded", error_model)
    @feature_permission_required("reports")
    @feature_permission_required("customers", level="write")
    @limit_year_exports
    def get(self, year: int):
        """Get the print-shop export for a year as an xlsx download."""
        organization = require_pwa_enabled()

        # Built in memory, never on disk: the sheet lists every ticket's secret (AT-372).
        export_file = export_print_shop_to_excel(year=year, org_slug=organization.slug)

        response = no_store(
            send_file(
                export_file.stream(),
                mimetype=XLSX_MIMETYPE,
                as_attachment=True,
                download_name=export_file.filename,
            )
        )
        log_export_created(
            EXPORT_PRINT_SHOP,
            lambda: ExportSize(export_file.record_count, export_file.row_count),
            year=year,
        )
        return response


@export_ns.route("/print-shop/<int:year>/qr-zip")
@export_ns.param("year", "Tombola year (e.g., 2026)")
class ExportPrintShopQrZipResource(Resource):
    """Download every ticket's QR code for a year as individual PNGs in one ZIP.

    Needs `customers:write` on top of `reports`, like the print-shop sheet:
    every QR code embeds its ticket's claim secret.
    """

    @export_ns.response(429, "Rate limit exceeded", error_model)
    @feature_permission_required("reports")
    @feature_permission_required("customers", level="write")
    @limit_year_exports
    def get(self, year: int):
        """Get a ZIP of `los_<year>_<number>.png` QR codes for all of a year's tickets."""
        org_slug = require_pwa_enabled().slug
        base_url = require_public_base_url()
        winning_numbers = WinningNumberService.get_winning_numbers_by_year(year)
        if not winning_numbers:
            raise NotFoundError(
                "No winning numbers found for this year",
                error_code="export.no_winning_numbers",
            )

        mem = BytesIO()
        with zipfile.ZipFile(mem, "w", zipfile.ZIP_DEFLATED) as zf:
            for wn in winning_numbers:
                claim_url = build_claim_url(base_url, org_slug, wn.claim_secret, wn.number)
                zf.writestr(f"los_{year}_{wn.number}.png", render_qr_png_bytes(claim_url))
        mem.seek(0)

        response = no_store(
            send_file(
                mem,
                mimetype="application/zip",
                as_attachment=True,
                download_name=f"tombola_{year}_qr_codes.zip",
            )
        )
        log_export_created(
            EXPORT_PRINT_SHOP_QR_ZIP, lambda: ExportSize(len(winning_numbers)), year=year
        )
        return response
