"""Admin ticket view: list a year's tickets and download their QR codes.

Every `WinningNumber` carries a `claim_secret`; these endpoints expose the
claim URL it resolves to and render that URL as a scannable QR code — the
same URL and rendering the print-shop Excel export uses, so a code
downloaded here is interchangeable with a printed one.

Both endpoints are GETs but require `customers:write`, not the method's
default `read`: the claim URL carries the ticket's secret, and holding it
lets anyone claim a still-blank ticket in the CustomerPWA.
"""

import io
from datetime import UTC, datetime
from math import ceil

from flask import request, send_file
from flask_restx import Resource

from app.core.shared.common_models import error_model
from app.core.shared.exceptions import ValidationError
from app.core.shared.utils.auth import feature_permission_required
from app.core.shared.utils.http_cache import NO_STORE_HEADERS, no_store
from app.core.shared.utils.sorting import validate_sort_params
from app.features.membership.customer.api.api_models import customer_ns
from app.features.membership.customer.api.winning_number_ticket_api_models import (
    winning_number_list_response,
)
from app.features.membership.customer.domain.models import WinningNumber
from app.features.membership.customer.domain.winning_number_service import (
    WINNING_NUMBER_SORTABLE_FIELDS,
    WinningNumberService,
)
from app.features.membership.organization.domain.current_organization import (
    get_current_organization,
    require_pwa_enabled,
)
from app.features.tombola.export.domain.claim_url import (
    build_claim_url,
    get_public_base_url,
    require_public_base_url,
)
from app.features.tombola.export.domain.export_audit import (
    EXPORT_TICKET_LIST,
    EXPORT_TICKET_QR,
    EXPORT_TICKET_QR_PREVIEW,
    ExportSize,
    log_export_created,
)
from app.features.tombola.export.domain.list_view import ListView
from app.features.tombola.export.domain.qr_image import (
    render_qr_png_bytes,
    render_qr_svg_bytes,
)

WINNING_NUMBER_STATUSES = ("all", "assigned", "unassigned")
QR_FORMATS = {"png": "image/png", "svg": "image/svg+xml"}


def serialize_ticket(winning_number: WinningNumber, base_url: str, org_slug: str) -> dict:
    """Serialize a ticket for the admin list, adding its claim URL and customer details.

    Args:
        winning_number: The ticket.
        base_url: The CustomerPWA's public base URL.
        org_slug: The current organization's slug.

    Returns:
        The ticket's `to_dict()` plus `claim_url`, `customer_name` and `customer_data_origin`.
    """
    data: dict = winning_number.to_dict()
    data["claim_url"] = build_claim_url(
        base_url, org_slug, winning_number.claim_secret, winning_number.number
    )
    customer = winning_number.customer
    data["customer_name"] = f"{customer.first_name} {customer.last_name}" if customer else None
    data["customer_data_origin"] = customer.data_origin if customer else None
    return data


@customer_ns.route("/winning-numbers")
class WinningNumberTicketList(Resource):
    """Paginated list of a year's tickets, blank and assigned."""

    @customer_ns.doc("list_winning_numbers", security="jwt")
    @customer_ns.param("year", "Year (defaults to the current calendar year)", type=int)
    @customer_ns.param("page", "Page number", type=int, default=1)
    @customer_ns.param("per_page", "Items per page", type=int, default=50)
    @customer_ns.param("search", "Ticket number prefix", type=str)
    @customer_ns.param("status", "Ticket status", type=str, enum=list(WINNING_NUMBER_STATUSES))
    @customer_ns.param(
        "sort_by", "Field to sort by", type=str, enum=list(WINNING_NUMBER_SORTABLE_FIELDS)
    )
    @customer_ns.param("sort_order", "Sort direction", type=str, enum=["asc", "desc"])
    @customer_ns.response(200, "Success", winning_number_list_response)
    @customer_ns.response(400, "Validation error", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @customer_ns.response(403, "Write permission on customers required", error_model)
    @feature_permission_required("customers", level="write")
    def get(self):
        """List a year's tickets with their claim URLs."""
        year = request.args.get("year", None, type=int) or datetime.now(UTC).year
        page = request.args.get("page", 1, type=int)
        per_page = request.args.get("per_page", 50, type=int)
        search = request.args.get("search", None, type=str)
        status = request.args.get("status", "all", type=str)
        sort_by = request.args.get("sort_by", None, type=str)
        sort_order = request.args.get("sort_order", None, type=str)

        if page < 1:
            raise ValidationError("Page must be >= 1", error_code="pagination.invalid_page")
        if per_page < 1 or per_page > 100:
            raise ValidationError(
                "Per page must be between 1 and 100", error_code="pagination.invalid_per_page"
            )
        if status not in WINNING_NUMBER_STATUSES:
            raise ValidationError(
                f"Invalid status. Allowed: {', '.join(WINNING_NUMBER_STATUSES)}", error_code="winning_number.status_invalid"
            )
        validate_sort_params(sort_by, sort_order, WINNING_NUMBER_SORTABLE_FIELDS)

        winning_numbers, total = WinningNumberService.get_paginated(
            year=year,
            page=page,
            per_page=per_page,
            search=search,
            status=status,  # type: ignore[arg-type]
            sort_by=sort_by,
            sort_order=sort_order,
        )
        # Listing stays available even with a misconfigured base URL, so an
        # admin can still see their tickets; only QR downloads refuse it.
        base_url = get_public_base_url()
        org_slug = get_current_organization().slug

        tickets = [serialize_ticket(wn, base_url, org_slug) for wn in winning_numbers]
        log_export_created(
            EXPORT_TICKET_LIST,
            lambda: ExportSize(len(tickets)),
            year=year,
            list_view=ListView(
                page=page,
                per_page=per_page,
                has_search=bool(search and search.strip()),
                has_status_filter=status != "all",
            ),
        )

        return {
            "winning_numbers": tickets,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": ceil(total / per_page) if total > 0 else 0,
            "year": year,
        }, 200, NO_STORE_HEADERS  # claim URLs carry the ticket secrets


@customer_ns.route("/winning-numbers/<int:winning_number_id>/qr")
@customer_ns.param("winning_number_id", "Winning number ID")
class WinningNumberQrCode(Resource):
    """QR code image for one ticket's claim URL."""

    @customer_ns.doc("get_winning_number_qr", security="jwt")
    @customer_ns.param("format", "Image format", type=str, enum=list(QR_FORMATS), default="png")
    @customer_ns.param(
        "download", "Send as attachment (1) or inline (0)", type=int, default=1
    )
    @customer_ns.response(200, "QR code image")
    @customer_ns.response(400, "Invalid format or base URL not configured", error_model)
    @customer_ns.response(
        403, "PWA disabled for this organization or write permission missing", error_model
    )
    @customer_ns.response(404, "Winning number not found", error_model)
    @customer_ns.response(401, "Unauthorized", error_model)
    @feature_permission_required("customers", level="write")
    def get(self, winning_number_id):
        """Render the ticket's claim URL as a PNG or SVG QR code."""
        image_format = request.args.get("format", "png", type=str)
        if image_format not in QR_FORMATS:
            raise ValidationError(
                f"Invalid QR format. Allowed: {', '.join(QR_FORMATS)}",
                error_code="winning_number.qr_format_invalid",
            )
        as_attachment = request.args.get("download", 1, type=int) != 0

        org_slug = require_pwa_enabled().slug
        winning_number = WinningNumberService.get_by_id(winning_number_id)
        base_url = require_public_base_url()
        claim_url = build_claim_url(
            base_url,
            org_slug,
            winning_number.claim_secret,
            winning_number.number,
        )
        content = (
            render_qr_png_bytes(claim_url)
            if image_format == "png"
            else render_qr_svg_bytes(claim_url)
        )

        # The image embeds the ticket's secret — never let a shared cache keep it.
        response = no_store(
            send_file(
                io.BytesIO(content),
                mimetype=QR_FORMATS[image_format],
                as_attachment=as_attachment,
                download_name=f"los_{winning_number.year}_{winning_number.number}.{image_format}",
            )
        )
        # SD-08: QR codes fetched one by one are an enumeration path for claim secrets (#1084).
        log_export_created(
            EXPORT_TICKET_QR if as_attachment else EXPORT_TICKET_QR_PREVIEW,
            lambda: ExportSize(1),
            year=winning_number.year,
            subject_type="winning_number",
            subject_id=winning_number.id,
        )
        return response
