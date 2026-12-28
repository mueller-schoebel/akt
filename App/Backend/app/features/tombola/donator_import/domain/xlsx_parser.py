"""Parses the donor/prize workbook format used for the Excel donator import.

Pure and Flask/DB-free by design — this module only turns an already-opened
openpyxl Workbook into in-memory draft data. See
Docs/documentation/specs/2026-09-01-donator-xlsx-import-design.md for the
full column mapping and the rationale behind each fallback rule.

Split across three files to stay under the repo's 200-line cap:
``xlsx_parser_types.py`` (column constants, draft dataclasses, exceptions),
``xlsx_parser_row.py`` (row/item-level building blocks), and this file
(sheet-level orchestration). ``DraftDonator``, ``ParsedImport``,
``SheetNotFoundError``, and the two ``MAX_*_LENGTH`` constants are
re-exported here so existing imports of this module keep working.
"""

import openpyxl

from app.features.tombola.donator_import.domain.xlsx_parser_row import (
    _aggregate_donor_notes,
    _cell_text,
    build_item,
    merge_key,
)
from app.features.tombola.donator_import.domain.xlsx_parser_types import (
    COL_EMAIL,
    COL_FIRMA,
    MAX_DONATOR_NAME_LENGTH,
    MAX_ITEM_NAME_LENGTH,
    DraftDonator,
    DraftItem,
    ParsedImport,
    SheetNotFoundError,
)

__all__ = [
    "MAX_DONATOR_NAME_LENGTH",
    "MAX_ITEM_NAME_LENGTH",
    "DraftDonator",
    "DraftItem",
    "ParsedImport",
    "SheetNotFoundError",
    "parse_donator_sheet",
]


def parse_donator_sheet(workbook: openpyxl.Workbook, sheet_name: str = "2026") -> ParsedImport:
    """Parse the donor/item rows out of ``sheet_name`` in ``workbook``.

    Args:
        workbook: An already-opened openpyxl Workbook (``data_only=True``
            recommended so formula cells resolve to values).
        sheet_name: The sheet to read. Only this one sheet is parsed.

    Returns:
        A ParsedImport with one DraftDonator per distinct "Firma" value,
        each holding its merged DraftItems.

    Raises:
        SheetNotFoundError: If ``sheet_name`` isn't in the workbook.
    """
    if sheet_name not in workbook.sheetnames:
        raise SheetNotFoundError(sheet_name)

    ws = workbook[sheet_name]
    all_rows = list(ws.iter_rows(min_row=2, values_only=True))
    data_rows = [row for row in all_rows if row and row[COL_FIRMA]]

    donor_order: list[str] = []
    rows_by_donor: dict[str, list[tuple]] = {}
    for row in data_rows:
        name = str(row[COL_FIRMA]).strip()
        if name not in rows_by_donor:
            rows_by_donor[name] = []
            donor_order.append(name)
        rows_by_donor[name].append(row)

    donors: list[DraftDonator] = []
    for name in donor_order:
        rows = rows_by_donor[name]
        first_email = next((_cell_text(r[COL_EMAIL]) for r in rows if _cell_text(r[COL_EMAIL])), None)

        merge_groups: dict[tuple, list[tuple]] = {}
        merge_order: list[tuple] = []
        for row in rows:
            key = merge_key(row)
            if key not in merge_groups:
                merge_groups[key] = []
                merge_order.append(key)
            merge_groups[key].append(row)

        items = [build_item(merge_groups[key]) for key in merge_order]

        donor_notes = _aggregate_donor_notes(rows)
        name_too_long = len(name) > MAX_DONATOR_NAME_LENGTH
        if name_too_long:
            too_long_note = (
                f"Spender-Name zu lang ({len(name)} Zeichen, "
                f"max. {MAX_DONATOR_NAME_LENGTH})"
            )
            donor_notes = f"{donor_notes}; {too_long_note}" if donor_notes else too_long_note

        donors.append(
            DraftDonator(
                name=name,
                email=first_email,
                notes=donor_notes,
                items=items,
                name_too_long=name_too_long,
            )
        )

    return ParsedImport(donors=donors)
