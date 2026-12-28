"""Neutralize spreadsheet formula injection in xlsx exports (#992, audit F-3).

User-controlled text (prize names, donor names and websites, notes, winner
names/addresses) is written into Excel exports. openpyxl stores any string
that starts with ``=`` as a live formula, and spreadsheet applications may
evaluate cells starting with ``+``, ``-``, ``@``, tab or carriage return as
well — e.g. ``=HYPERLINK(...)`` exfiltrating data on click. Following the
OWASP "CSV injection" guidance, such strings are prefixed with a single quote
so they are stored and shown as plain text.

Only ``str`` values are touched: numbers (negative ones included), dates,
booleans and ``None`` keep their type. The exports never emit intentional
formulas (totals are computed in Python), so sanitizing every string cell
is safe.
"""

from typing import Any

from openpyxl import Workbook

FORMULA_TRIGGER_CHARS = ("=", "+", "-", "@", "\t", "\r")
"""Leading characters that make a spreadsheet application treat a cell as a formula."""


def sanitize_cell_value(value: Any) -> Any:
    """Return `value` with a leading single quote if it is a formula-like string.

    Args:
        value: Any cell value.

    Returns:
        ``"'" + value`` for strings starting with a trigger character,
        otherwise `value` unchanged (non-strings are never modified). The
        result is idempotent: an already-prefixed string no longer starts
        with a trigger character.
    """
    if isinstance(value, str) and value.startswith(FORMULA_TRIGGER_CHARS):
        return "'" + value
    return value


def sanitize_workbook(workbook: Workbook) -> None:
    """Neutralize every formula-like string cell of `workbook` in place.

    Detection works on the string value rather than the cell's ``data_type``
    because openpyxl has already classified ``"=..."`` as a formula (``"f"``)
    on assignment; re-assigning the prefixed value turns it back into a
    string cell (``"s"``).

    Args:
        workbook: The finished workbook, before it is serialized.
    """
    for worksheet in workbook.worksheets:
        for row in worksheet.iter_rows():
            for cell in row:
                sanitized = sanitize_cell_value(cell.value)
                if sanitized is not cell.value:
                    cell.value = sanitized
