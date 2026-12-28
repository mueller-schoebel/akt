"""Tests for the donator-import xlsx parser.

Builds small synthetic workbooks in-memory rather than depending on any
real donor data file — the real workbook this feature was built for
(example/output.xlsx) is gitignored and contains real business data, so
it must never become a committed test fixture.
"""

import openpyxl
import pytest

from app.features.tombola.donator_import.domain.xlsx_parser import (
    MAX_DONATOR_NAME_LENGTH,
    MAX_ITEM_NAME_LENGTH,
    SheetNotFoundError,
    parse_donator_sheet,
)

HEADER_ROW = [
    "Firma", "da?", "Ansprech\npartner", "E-Mail", "Anzahl", None, "Notizen",
    "Homepage", "Wert", "Info", "min. Tag", "max. Tag", "Logo",
    "Gutschein gültig bis", "Neu 2026",
]


def _make_workbook(sheet_name: str, rows: list[tuple]) -> openpyxl.Workbook:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name
    ws.append(HEADER_ROW)
    for row in rows:
        ws.append(row)
    return wb


def test_missing_sheet_raises_sheet_not_found_error():
    wb = _make_workbook("not-2026", [])
    with pytest.raises(SheetNotFoundError):
        parse_donator_sheet(wb, sheet_name="2026")


def test_simple_row_maps_to_one_donor_and_one_item():
    wb = _make_workbook(
        "2026",
        [("Firma 1", "ja", "Elke", "elke@example.com", 5, "Buch", "Ein Buch", None, 50, None, None, None, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert len(result.donors) == 1
    donor = result.donors[0]
    assert donor.name == "Firma 1"
    assert donor.email == "elke@example.com"
    assert len(donor.items) == 1
    item = donor.items[0]
    assert item.name == "Buch"
    assert item.quantity == 5
    assert item.unit_price == 10.0  # 50 / 5
    assert item.raffle_start_day == 1
    assert item.raffle_end_day == 24
    assert item.value_missing is False
    assert item.quantity_missing is False


def test_missing_value_falls_back_and_flags_the_item():
    wb = _make_workbook(
        "2026",
        [("Firma 2", None, None, None, 2, "Gutschein", "Ein Gutschein", None, None, None, None, None, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    item = result.donors[0].items[0]
    assert item.unit_price == 0.0
    assert item.value_missing is True
    assert "Wert unbekannt" in item.notes


def test_missing_quantity_falls_back_and_flags_the_item():
    wb = _make_workbook(
        "2026",
        [("Firma 3", None, None, None, "Anzahl besprechen", "Sache", "Notiz", None, 100, None, None, None, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    item = result.donors[0].items[0]
    assert item.quantity == 1
    assert item.quantity_missing is True
    assert "Anzahl unbekannt: 'Anzahl besprechen'" in item.notes


def test_same_donor_same_item_name_same_unit_price_merges_and_sums_quantity():
    wb = _make_workbook(
        "2026",
        [
            ("Firma 4", None, None, None, 2, "Tasse", "Notiz A", None, 20, None, None, None, None, None, None),
            ("Firma 4", None, None, None, 3, "Tasse", "Notiz B", None, 30, None, None, None, None, None, None),
        ],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert len(result.donors) == 1
    assert len(result.donors[0].items) == 1
    item = result.donors[0].items[0]
    assert item.quantity == 5  # 2 + 3
    assert item.unit_price == 10.0  # both rows compute to 10.0/unit
    assert item.merged_row_count == 2


def test_different_unit_price_does_not_merge():
    wb = _make_workbook(
        "2026",
        [
            ("Firma 5", None, None, None, 1, "Tasse", "Notiz A", None, 10, None, None, None, None, None, None),
            ("Firma 5", None, None, None, 1, "Tasse", "Notiz B", None, 20, None, None, None, None, None, None),
        ],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert len(result.donors[0].items) == 2


def test_donor_level_fields_aggregate_across_rows_with_distinct_values_joined():
    wb = _make_workbook(
        "2026",
        [
            ("Firma 6", "ja", "Elke", None, 1, "Buch", "Notiz A", "www.a.de", 10, None, None, None, None, None, None),
            ("Firma 6", "ja", "Max", None, 1, "Tasse", "Notiz B", "www.a.de", 10, None, None, None, None, None, None),
        ],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert len(result.donors) == 1
    notes = result.donors[0].notes
    assert "Elke" in notes
    assert "Max" in notes
    # Homepage is identical across both rows — must appear only once, not duplicated.
    assert notes.count("www.a.de") == 1


def test_day_range_columns_map_to_raffle_start_and_end_day():
    wb = _make_workbook(
        "2026",
        [("Firma 7", None, None, None, 1, "Sache", "Notiz", None, 10, None, 5, 8, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    item = result.donors[0].items[0]
    assert item.raffle_start_day == 5
    assert item.raffle_end_day == 8


def test_row_with_only_firma_and_nothing_else_is_still_included():
    """A footer/summary-style row (like a real 'Gesamt' row) is parsed like any
    other row — filtering it out is a preview-UI concern (deselect), not the
    parser's job (spec: rows are never hard-filtered by a name heuristic)."""
    wb = _make_workbook("2026", [("Gesamt", None, None, None, None, None, None, None, None, None, None, None, None, None, None)])
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert len(result.donors) == 1
    assert result.donors[0].name == "Gesamt"
    assert result.donors[0].items[0].quantity == 1
    assert result.donors[0].items[0].quantity_missing is True


def test_row_with_no_firma_is_skipped():
    wb = _make_workbook("2026", [(None, None, None, None, 1, "x", "y", None, 10, None, None, None, None, None, None)])
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert result.donors == []


def test_day_range_outside_1_to_24_is_clamped_flagged_and_annotated():
    wb = _make_workbook(
        "2026",
        [("Firma 8", None, None, None, 1, "Sache", None, None, 10, None, 0, 99, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    item = result.donors[0].items[0]
    # 0 is falsy, so min. Tag falls back to the default 1; max. Tag 99 clamps to 24.
    assert item.raffle_start_day == 1
    assert item.raffle_end_day == 24
    assert item.range_invalid is True
    assert "Tagesbereich ungültig" in item.notes


def test_day_range_with_start_after_end_is_flagged_and_reset_to_the_full_range():
    wb = _make_workbook(
        "2026",
        [("Firma 9", None, None, None, 1, "Sache", None, None, 10, None, 20, 5, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    item = result.donors[0].items[0]
    assert (item.raffle_start_day, item.raffle_end_day) == (1, 24)
    assert item.range_invalid is True
    assert "Tagesbereich ungültig" in item.notes


def test_valid_day_range_is_not_flagged():
    wb = _make_workbook(
        "2026",
        [("Firma 10", None, None, None, 1, "Sache", None, None, 10, None, 3, 7, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    item = result.donors[0].items[0]
    assert item.range_invalid is False
    assert "Tagesbereich" not in item.notes


def test_over_long_item_name_is_flagged_not_truncated():
    long_name = "P" * (MAX_ITEM_NAME_LENGTH + 1)
    wb = _make_workbook(
        "2026",
        [("Firma 11", None, None, None, 1, long_name, None, None, 10, None, None, None, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    item = result.donors[0].items[0]
    assert item.name == long_name  # never silently truncated
    assert item.name_too_long is True
    assert "Preis-Name zu lang" in item.notes


def test_over_long_donator_name_is_flagged_not_truncated():
    long_name = "F" * (MAX_DONATOR_NAME_LENGTH + 1)
    wb = _make_workbook(
        "2026",
        [(long_name, None, None, None, 1, "Sache", None, None, 10, None, None, None, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    donor = result.donors[0]
    assert donor.name == long_name
    assert donor.name_too_long is True
    assert "Spender-Name zu lang" in donor.notes


def test_normal_length_names_are_not_flagged():
    wb = _make_workbook(
        "2026",
        [("Firma 12", None, None, None, 1, "Sache", None, None, 10, None, None, None, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert result.donors[0].name_too_long is False
    assert result.donors[0].items[0].name_too_long is False
