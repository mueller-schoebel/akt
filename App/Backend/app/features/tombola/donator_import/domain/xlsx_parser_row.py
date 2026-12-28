"""Row/item-level building blocks for the donator-import parser.

Split out of ``xlsx_parser.py`` to keep each file under the repo's
200-line cap. ``parse_donator_sheet`` (in ``xlsx_parser.py``) drives these
per-row/per-merge-group helpers; this module has no knowledge of the
workbook or sheet iteration itself.
"""

from app.features.tombola.donator_import.domain.xlsx_parser_types import (
    COL_ANZAHL,
    COL_CONTACT,
    COL_GUTSCHEIN_BIS,
    COL_HOMEPAGE,
    COL_ITEM_NAME,
    COL_LOGO,
    COL_MAX_TAG,
    COL_MIN_TAG,
    COL_NEU,
    COL_NOTIZEN,
    COL_STATUS,
    COL_WERT,
    DEFAULT_RAFFLE_END_DAY,
    DEFAULT_RAFFLE_START_DAY,
    MAX_ITEM_NAME_LENGTH,
    DraftItem,
)


def _to_number(value: object) -> float | None:
    """Return value as a float if it's a real number, else None."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _cell_text(value: object) -> str | None:
    """Normalize a cell value to a stripped, non-empty string or None."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _aggregate_donor_notes(raw_rows: list[tuple]) -> str | None:
    """Build the Donator.notes text from the B/C/H/M/N/O columns of all of a donor's rows.

    Each field is labeled and distinct values across rows are joined with
    "; " — a value that repeats identically across rows appears only once.
    """
    labels_and_cols = [
        ("Status", COL_STATUS),
        ("Ansprechpartner", COL_CONTACT),
        ("Homepage", COL_HOMEPAGE),
        ("Logo", COL_LOGO),
        ("Gutschein gültig bis", COL_GUTSCHEIN_BIS),
        ("Neu 2026", COL_NEU),
    ]
    parts: list[str] = []
    for label, col in labels_and_cols:
        seen: list[str] = []
        for row in raw_rows:
            text = _cell_text(row[col]) if col < len(row) else None
            if text and text not in seen:
                seen.append(text)
        if seen:
            parts.append(f"{label}: {'; '.join(seen)}")
    return "; ".join(parts) if parts else None


def _normalize_raffle_days(
    start_day: int, end_day: int, extra_notes: list[str]
) -> tuple[int, int, bool]:
    """Clamp raffle days into 1..24 (and fix start > end), annotating ``extra_notes``.

    ``Item``'s DB constraints and ``validate_new_item_fields`` reject days
    outside 1..24 or a start after the end — without this, such a row would
    only blow up mid-commit, after earlier rows were already written. The
    original values are preserved in the item's notes rather than silently
    dropped, and the returned flag drives a preview badge.

    Args:
        start_day: The raw ``min. Tag`` value from column K.
        end_day: The raw ``max. Tag`` value from column L.
        extra_notes: The item's note fragments; an explanatory entry is
            appended in place when anything had to be corrected.

    Returns:
        A ``(start_day, end_day, range_invalid)`` tuple with both days
        guaranteed to satisfy ``1 <= start <= end <= 24``.
    """
    clamped_start = min(max(start_day, 1), 24)
    clamped_end = min(max(end_day, 1), 24)
    range_invalid = (clamped_start, clamped_end) != (start_day, end_day)

    if clamped_start > clamped_end:
        range_invalid = True
        clamped_start, clamped_end = DEFAULT_RAFFLE_START_DAY, DEFAULT_RAFFLE_END_DAY

    if range_invalid:
        extra_notes.append(
            f"Tagesbereich ungültig: '{start_day}'-'{end_day}' "
            f"→ korrigiert auf {clamped_start}-{clamped_end}"
        )

    return clamped_start, clamped_end, range_invalid


def merge_key(row: tuple) -> tuple:
    """The (donor name, item name, unit price) merge key for one row."""
    item_name = _cell_text(row[COL_ITEM_NAME]) or "Unbenannter Preis"
    raw_quantity = _to_number(row[COL_ANZAHL])
    raw_value = _to_number(row[COL_WERT])
    row_quantity = raw_quantity if raw_quantity and raw_quantity > 0 else 1
    unit_price = round(raw_value / row_quantity, 2) if raw_value is not None else 0.0
    # The donor name is stripped/stringified here exactly as in
    # parse_donator_sheet's grouping — otherwise "Firma " and "Firma" would
    # land in the same donor but in two different merge groups.
    donor_name = str(row[0]).strip()
    return (donor_name, item_name, unit_price)


def build_item(rows: list[tuple]) -> DraftItem:
    """Build one (possibly merged) DraftItem from a list of raw rows sharing the same merge key."""
    first = rows[0]
    item_name = _cell_text(first[COL_ITEM_NAME]) or "Unbenannter Preis"

    total_quantity = 0
    quantity_missing = False
    value_missing = False
    extra_notes: list[str] = []
    unit_price = 0.0

    for row in rows:
        raw_quantity = row[COL_ANZAHL] if len(row) > COL_ANZAHL else None
        raw_value = row[COL_WERT] if len(row) > COL_WERT else None
        quantity_number = _to_number(raw_quantity)
        value_number = _to_number(raw_value)

        if quantity_number is None or quantity_number <= 0:
            quantity_missing = True
            total_quantity += 1
            if raw_quantity is not None:
                extra_notes.append(f"Anzahl unbekannt: '{raw_quantity}'")
        else:
            total_quantity += int(quantity_number)

        if value_number is None:
            value_missing = True
            extra_notes.append("Wert unbekannt")
        else:
            row_quantity = quantity_number if quantity_number and quantity_number > 0 else 1
            unit_price = value_number / row_quantity

        row_notes = _cell_text(row[COL_NOTIZEN]) if len(row) > COL_NOTIZEN else None
        if row_notes:
            extra_notes.append(row_notes)

    min_tag = _to_number(first[COL_MIN_TAG]) if len(first) > COL_MIN_TAG else None
    max_tag = _to_number(first[COL_MAX_TAG]) if len(first) > COL_MAX_TAG else None
    raw_start = int(min_tag) if min_tag else DEFAULT_RAFFLE_START_DAY
    raw_end = int(max_tag) if max_tag else DEFAULT_RAFFLE_END_DAY

    start_day, end_day, range_invalid = _normalize_raffle_days(raw_start, raw_end, extra_notes)

    name_too_long = len(item_name) > MAX_ITEM_NAME_LENGTH
    if name_too_long:
        extra_notes.append(
            f"Preis-Name zu lang ({len(item_name)} Zeichen, max. {MAX_ITEM_NAME_LENGTH})"
        )

    return DraftItem(
        name=item_name,
        quantity=total_quantity,
        unit_price=round(unit_price, 2),
        notes="; ".join(extra_notes),
        raffle_start_day=start_day,
        raffle_end_day=end_day,
        value_missing=value_missing,
        quantity_missing=quantity_missing,
        merged_row_count=len(rows),
        range_invalid=range_invalid,
        name_too_long=name_too_long,
    )
