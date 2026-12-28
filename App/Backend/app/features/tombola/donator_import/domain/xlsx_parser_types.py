"""Column constants, draft dataclasses, and exceptions for the donator-import parser.

Split out of ``xlsx_parser.py`` to keep each file under the repo's
200-line cap — this module has no parsing logic of its own, only the
shapes the parser (``xlsx_parser_row.py``, ``xlsx_parser.py``) produces.
"""

from dataclasses import dataclass, field

# Column indices (0-based) into each data row, matching the fixed header
# layout of the "2026" sheet. Column F (index 5) has no header text in the
# source workbook — confirmed not a rendering artifact (no merged cells) —
# and holds the item's short name.
COL_FIRMA = 0
COL_STATUS = 1
COL_CONTACT = 2
COL_EMAIL = 3
COL_ANZAHL = 4
COL_ITEM_NAME = 5
COL_NOTIZEN = 6
COL_HOMEPAGE = 7
COL_WERT = 8
COL_MIN_TAG = 10
COL_MAX_TAG = 11
COL_LOGO = 12
COL_GUTSCHEIN_BIS = 13
COL_NEU = 14

DEFAULT_RAFFLE_START_DAY = 1
DEFAULT_RAFFLE_END_DAY = 24

# Mirrors the DB column widths of Donator.name (String(100)) and
# Item.name (String(200)). Over-long values are *flagged*, never truncated —
# the admin gets a badge in the preview and decides what to do, consistent
# with the rest of this parser's "annotate, never silently fix" philosophy.
MAX_DONATOR_NAME_LENGTH = 100
MAX_ITEM_NAME_LENGTH = 200


class SheetNotFoundError(Exception):
    """Raised when the requested sheet name isn't present in the workbook."""

    def __init__(self, sheet_name: str):
        """Store the missing sheet name and build the exception message."""
        self.sheet_name = sheet_name
        super().__init__(f"Sheet {sheet_name!r} not found in workbook")


@dataclass
class DraftItem:
    """A single item (prize) draft parsed from one or more merged rows."""

    name: str
    quantity: int
    unit_price: float
    notes: str
    raffle_start_day: int = DEFAULT_RAFFLE_START_DAY
    raffle_end_day: int = DEFAULT_RAFFLE_END_DAY
    value_missing: bool = False
    quantity_missing: bool = False
    merged_row_count: int = 1
    range_invalid: bool = False
    name_too_long: bool = False


@dataclass
class DraftDonator:
    """A single donor draft, aggregated across all of its rows."""

    name: str
    email: str | None
    notes: str | None
    items: list[DraftItem] = field(default_factory=list)
    name_too_long: bool = False


@dataclass
class ParsedImport:
    """The full parse result for one sheet."""

    donors: list[DraftDonator] = field(default_factory=list)
