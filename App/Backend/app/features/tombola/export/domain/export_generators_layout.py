"""'Druck-Layout' Excel sheet generator, split out to keep export_generators.py under the file-length limit."""

from collections import defaultdict

from flask_babel import gettext
from openpyxl import Workbook

from app.features.membership.donator.domain.models import Donator
from app.features.tombola.export.domain.donator_logo_image import (
    render_donator_logo_image,
)
from app.features.tombola.export.domain.export_file import ExportFile
from app.features.tombola.export.domain.export_generators import auto_width


def export_druck_layout(assignments: list, year: int) -> ExportFile:
    """Generate the 'Druck-Layout' Excel sheet with translations."""
    wb = Workbook()
    ws = wb.active
    ws.title = gettext("Druck-Layout")
    ws.append(
        [
            gettext("Tag"),
            gettext("Preis"),
            gettext("Preis Anzahl"),
            gettext("Website"),
            gettext("Logo"),
        ]
    )

    agg: defaultdict[tuple[str, str], int] = defaultdict(int)
    donators: dict[tuple[str, str], Donator | None] = {}
    for a in assignments:
        key = (
            a.draw_date.isoformat() if a.draw_date else "",
            a.item.name if a.item else "",
        )
        agg[key] += a.quantity or 1
        donators.setdefault(key, a.item.donator if a.item else None)

    for (tag, item_name), qty in sorted(agg.items()):
        donator = donators.get((tag, item_name))
        ws.append([tag, item_name, qty, donator.website_url if donator and donator.website_url else ""])
        logo = render_donator_logo_image(donator)
        if logo is not None:
            row = ws.max_row
            ws.row_dimensions[row].height = logo.height * 0.75 + 4
            ws.add_image(logo, f"E{row}")
    auto_width(ws)
    ws.column_dimensions["E"].width = 16
    return ExportFile.from_workbook(
        wb, f"tombola_{year}_druck_layout.xlsx", record_count=len(assignments)
    )
