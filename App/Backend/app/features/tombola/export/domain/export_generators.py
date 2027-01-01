"""Helper functions to generate individual Excel sheets for the Tombola report with i18n support."""

from collections.abc import Sequence
from datetime import date

from babel.numbers import get_currency_symbol
from flask import current_app
from flask_babel import gettext
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.core.shared.db.org_context import get_current_org_session
from app.features.membership.customer.domain.models import WinningNumber
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import current_draw_ids
from app.features.tombola.export.domain.claim_url import build_claim_url
from app.features.tombola.export.domain.export_file import ExportFile
from app.features.tombola.export.domain.export_generators_currency import (
    currency_number_format,
)
from app.features.tombola.export.domain.qr_image import render_qr_image
from app.features.tombola.item.domain.item_model import Item


def auto_width(ws):
    """Adjust column widths dynamically based on content."""
    for column_cells in ws.columns:
        length = max(
            (len(str(cell.value)) if cell.value is not None else 0)
            for cell in column_cells
        )
        col_letter = get_column_letter(column_cells[0].column)
        ws.column_dimensions[col_letter].width = min(max(length + 2, 10), 50)


def export_tuerchen_list(assignments: list, year: int) -> ExportFile:
    """Generate the 'Türchen-Liste' Excel sheet with translations."""
    wb = Workbook()
    ws = wb.active
    ws.title = gettext("Türchen-Liste")
    ws.append([gettext("Datum"), gettext("Preis"), gettext("Gewinnnummer")])
    for a in assignments:
        date_str = a.draw_date.isoformat() if a.draw_date else ""
        preis_label = f"{a.item.name if a.item else ''}"
        if a.quantity and a.quantity != 1:
            preis_label = f"{preis_label} (x{a.quantity})"
        number = a.winning_number if a.has_winner else gettext("Ohne Gewinner")
        ws.append([date_str, preis_label, number])
    auto_width(ws)
    return ExportFile.from_workbook(
        wb, f"tombola_{year}_tuerchen.xlsx", record_count=len(assignments)
    )


def export_ordnungsamt_vorher(year: int, currency: str = "EUR") -> ExportFile:
    """Generate the 'Ordnungsamt-vorher' Excel sheet with translations."""
    wb = Workbook()
    ws = wb.active
    ws.title = gettext("Ordnungsamt-vorher")
    ws.append(
        [
            gettext("Spender"),
            gettext("Preis"),
            gettext("Anzahl"),
            gettext("Preis (%(symbol)s/Stück)", symbol=get_currency_symbol(currency, locale="de_DE")),
            gettext("Gesamtpreis"),
            gettext("Gezogen an Tagen"),
        ]
    )

    session = get_current_org_session()
    items = session.query(Item).options(joinedload(Item.donator)).filter(Item.year == year).all()
    items_sorted = sorted(
        items, key=lambda it: (it.donator.name if it.donator else "", it.name)
    )

    total_all = 0.0
    for item in items_sorted:
        donator_name = item.donator.name if item.donator else ""
        qty = item.quantity
        unit = float(item.unit_price) if item.unit_price is not None else 0.0
        total = qty * unit
        drawn_dates_stmt = (
            select(DrawAssignment.draw_date)
            .join(DrawResult)
            .where(
                DrawAssignment.item_id == item.id,
                DrawResult.year == year,
                DrawResult.id.in_(current_draw_ids()),
            )
            .distinct()
        )
        drawn_dates: Sequence[date] = session.execute(drawn_dates_stmt).scalars().all()
        dates_list = ", ".join(sorted({d.isoformat() for d in drawn_dates if d}))
        ws.append([donator_name, item.name, qty, unit, total, dates_list])
        total_all += total

    ws.append(["", "", "", gettext("Gesamt"), total_all, ""])

    for row in ws.iter_rows(min_row=2, min_col=4, max_col=5):
        for cell in row:
            if isinstance(cell.value, int | float):
                cell.number_format = currency_number_format(currency)

    auto_width(ws)
    return ExportFile.from_workbook(
        wb, f"tombola_{year}_ordnungsamt_vorher.xlsx", record_count=len(items)
    )


def export_ordnungsamt_nacher(
    assignments: list, year: int, currency: str = "EUR"
) -> ExportFile:
    """Generate the 'Ordnungsamt-Nacher' Excel sheet with translations."""
    wb = Workbook()
    ws = wb.active
    ws.title = gettext("Ordnungsamt-Nacher")
    ws.append(
        [
            gettext("Tag"),
            gettext("Preis"),
            gettext("Spender"),
            gettext("Preis Abgeholt"),
            gettext("Preis Nicht Abgeholt"),
        ]
    )

    collected_sum = 0.0
    not_collected_sum = 0.0
    for a in assignments:
        tag = a.draw_date.isoformat() if a.draw_date else ""
        item_name = a.item.name if a.item else ""
        donator = a.item.donator.name if a.item and a.item.donator else ""
        unit_price = (
            float(a.item.unit_price)
            if a.item and a.item.unit_price is not None
            else 0.0
        )
        qty = a.quantity or 1
        status = (a.status or "").lower()
        collected = status == "verteilt"
        if collected:
            price_abgeholt = unit_price * qty
            price_not = 0.0
        else:
            price_abgeholt = 0.0
            price_not = unit_price * qty

        ws.append([tag, item_name, donator, price_abgeholt, price_not])
        collected_sum += price_abgeholt
        not_collected_sum += price_not

    ws.append(["", "", gettext("Gesamt abgeholt"), collected_sum, ""])
    ws.append(["", "", gettext("Gesamt nicht abgeholt"), "", not_collected_sum])

    for row in ws.iter_rows(min_row=2, min_col=4, max_col=5):
        for cell in row:
            if isinstance(cell.value, int | float):
                cell.number_format = currency_number_format(currency)

    auto_width(ws)
    return ExportFile.from_workbook(
        wb, f"tombola_{year}_ordnungsamt_nacher.xlsx", record_count=len(assignments)
    )


def export_print_shop_list(
    winning_numbers: list[WinningNumber], year: int, org_slug: str
) -> ExportFile:
    """Generate the print-shop Excel sheet: winning number, claim_secret, QR code (+ URL).

    HAP-25: printed on physical tickets before any customer is linked, so
    the print shop scans the QR-Code column and prints `number` next to
    it. `org_slug` builds the customer-facing claim URL each secret will
    resolve to once the PWA's Account Mode (HAP-22) exists. The URL's
    `?number=` query param carries the winning number alongside the
    secret, so scanning the QR code alone claims the ticket without the
    customer having to type the number by hand (HAP-22 requires both to
    match). The QR-Code-URL text column is kept alongside the rendered
    image (HAP-48) as a human-readable fallback/debug aid.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = gettext("Druckerei-Export")
    ws.append(
        [gettext("Gewinnnummer"), gettext("Claim-Secret"), gettext("QR-Code-URL"), gettext("QR-Code")]
    )

    base_url = current_app.config["PUBLIC_APP_BASE_URL"]
    for row, wn in enumerate(sorted(winning_numbers, key=lambda w: w.number), start=2):
        qr_code_url = build_claim_url(base_url, org_slug, wn.claim_secret, wn.number)
        ws.append([wn.number, str(wn.claim_secret), qr_code_url])
        ws.row_dimensions[row].height = 70
        ws.add_image(render_qr_image(qr_code_url), f"D{row}")

    auto_width(ws)
    ws.column_dimensions["D"].width = 14
    return ExportFile.from_workbook(
        wb, f"tombola_{year}_druckerei.xlsx", record_count=len(winning_numbers)
    )
