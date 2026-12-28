"""Orchestrates the donator-import parser into actual Donator/Item writes."""

import io
import zipfile
from dataclasses import dataclass

import openpyxl
from openpyxl.utils.exceptions import InvalidFileException

from app.core.shared.exceptions import ValidationError
from app.features.membership.donator.domain.services import DonatorService
from app.features.tombola.donator_import.domain.xlsx_parser import (
    DraftDonator,
    ParsedImport,
    SheetNotFoundError,
    parse_donator_sheet,
)
from app.features.tombola.item.domain.item_service import ItemService

SHEET_NAME = "2026"


@dataclass
class ImportResult:
    """Summary of a completed commit()."""

    donators_created: int
    items_created: int


class ImportService:
    """Service class for the donator/item Excel import feature."""

    @staticmethod
    def preview(file_bytes: bytes) -> ParsedImport:
        """Parse an uploaded workbook's bytes into draft donors/items, without writing anything.

        Raises:
            ValidationError: ``import.invalid_file`` if the bytes aren't a
                readable xlsx workbook; ``import.sheet_not_found`` if the
                fixed sheet name isn't present; ``import.parse_error`` for
                any other failure while reading the sheet's rows.
        """
        try:
            workbook = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
        except (InvalidFileException, zipfile.BadZipFile) as e:
            # openpyxl raises InvalidFileException for unsupported file
            # extensions (when given a path) and zipfile.BadZipFile when the
            # bytes themselves aren't a valid zip/xlsx archive (the case an
            # in-memory upload actually hits) — both mean "not a valid xlsx".
            raise ValidationError("Uploaded file is not a valid xlsx workbook", error_code="import.invalid_file") from e  # noqa: TRY003

        try:
            return parse_donator_sheet(workbook, sheet_name=SHEET_NAME)
        except SheetNotFoundError as e:
            raise ValidationError(f"Sheet '{SHEET_NAME}' not found in workbook", error_code="import.sheet_not_found") from e  # noqa: TRY003
        except Exception as e:
            # Catch-all, deliberately last so the two specific cases above keep
            # their own error codes: a workbook can load fine and still break
            # mid-parse (unexpected cell types, short/ragged rows). Without
            # this the request would surface as an untranslated 500 instead of
            # the spec's `import.parse_error`.
            raise ValidationError("Failed to parse workbook", error_code="import.parse_error") from e  # noqa: TRY003

    @staticmethod
    def commit(donors: list[DraftDonator], year: int) -> ImportResult:
        """Write the given draft donors/items to the database.

        Each donor becomes one Donator row; each of its items becomes one
        Item row via the existing DonatorService/ItemService (so the same
        validation — e.g. year-locked-after-draw — applies as manual
        creation would get).
        """
        donators_created = 0
        items_created = 0

        for draft_donor in donors:
            donator = DonatorService.create_donator(
                name=draft_donor.name,
                email=draft_donor.email,
                notes=draft_donor.notes,
            )
            donators_created += 1

            for draft_item in draft_donor.items:
                ItemService.create_item(
                    name=draft_item.name,
                    quantity=draft_item.quantity,
                    donator_id=donator.id,
                    unit_price=draft_item.unit_price,
                    raffle_start_day=draft_item.raffle_start_day,
                    raffle_end_day=draft_item.raffle_end_day,
                    year=year,
                    notes=draft_item.notes or None,
                )
                items_created += 1

        return ImportResult(donators_created=donators_created, items_created=items_created)
