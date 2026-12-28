"""Helper functions to generate the shipping Excel export sheet with i18n support."""

from collections import defaultdict

from flask_babel import gettext
from openpyxl import Workbook

from app.core.shared.db.org_context import get_current_org_session
from app.features.tombola.export.domain.export_file import ExportFile
from app.features.tombola.export.domain.export_generators import auto_width


def export_shipping_list(assignments: list, year: int) -> ExportFile:
    """Generate the 'Versandliste' Excel file with localized sheets and data."""
    from app.features.membership.customer.domain.models import WinningNumber

    # Group assignments by delivery method name
    by_delivery = defaultdict(list)
    for a in assignments:
        if a.winning_number is not None:
            method = a.delivery_method or "Versand"
            by_delivery[method].append(a)

    wb = Workbook()
    default_sheet = wb.active

    if not by_delivery:
        # Create at least one localized empty sheet
        ws = wb.create_sheet(title=gettext("Versand"))
        ws.append(
            [
                gettext("Gewinn"),
                gettext("Spender"),
                gettext("Gewinnnummer"),
                gettext("Gewinner"),
                gettext("Adresse"),
                gettext("Status"),
                gettext("Notizen"),
            ]
        )
        auto_width(ws)
    else:
        for method in sorted(by_delivery.keys()):
            # Translate default delivery methods for sheets titles
            sheet_title = (
                gettext("Versand")
                if method == "Versand"
                else (gettext("Abholung") if method == "Abholung" else method)
            )

            # Excel sheet title limit is 31 characters
            sheet_title = sheet_title[:31]

            ws = wb.create_sheet(title=sheet_title)
            ws.append(
                [
                    gettext("Gewinn"),
                    gettext("Spender"),
                    gettext("Gewinnnummer"),
                    gettext("Gewinner"),
                    gettext("Adresse"),
                    gettext("Status"),
                    gettext("Notizen"),
                ]
            )

            # Sort assignments by winning number
            sorted_assignments = sorted(
                by_delivery[method], key=lambda x: x.winning_number or 0
            )
            session = get_current_org_session()
            for a in sorted_assignments:
                winner_name = ""
                winner_address = ""
                winning_num_obj = session.query(WinningNumber).filter_by(
                    number=a.winning_number
                ).first()
                if winning_num_obj and winning_num_obj.customer:
                    cust = winning_num_obj.customer
                    winner_name = cust.full_name
                    if cust.street or cust.postal_code or cust.city:
                        winner_address = (
                            f"{cust.street or ''}, {cust.postal_code or ''} {cust.city or ''}"
                        ).strip(", ")

                item_name = a.item.name if a.item else ""
                if a.quantity and a.quantity != 1:
                    item_name = f"{item_name} (x{a.quantity})"

                donator_name = a.item.donator.name if a.item and a.item.donator else ""

                # Translate status values ("offen", "verteilt", "problem")
                status_label = (
                    gettext("offen")
                    if a.status == "offen"
                    else (
                        gettext("verteilt")
                        if a.status == "verteilt"
                        else (gettext("problem") if a.status == "problem" else a.status)
                    )
                )

                ws.append(
                    [
                        item_name,
                        donator_name,
                        a.winning_number,
                        winner_name,
                        winner_address,
                        status_label,
                        a.notes or "",
                    ]
                )
            auto_width(ws)

    # Clean up empty default sheet
    if default_sheet in wb.worksheets:
        wb.remove(default_sheet)

    shipped = sum(len(rows) for rows in by_delivery.values())
    return ExportFile.from_workbook(
        wb, f"tombola_{year}_versandliste.xlsx", record_count=shipped
    )
