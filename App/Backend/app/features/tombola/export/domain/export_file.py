"""In-memory export file: a generated workbook and the name it's downloaded under."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

from openpyxl import Workbook

from app.features.tombola.export.domain.formula_sanitizer import sanitize_workbook


@dataclass(frozen=True)
class ExportFile:
    """A generated export, held in memory instead of on disk (AT-372).

    Exports used to be written to the instance export directory under a
    fixed `tombola_<year>_<type>.xlsx` name shared by every organization and
    then streamed back by path, so a concurrent export of another org for
    the same year could overwrite the file in between — handing one org the
    other's claim secrets or winner addresses.

    Attributes:
        filename: Download name, e.g. `tombola_2026_druckerei.xlsx`.
        content: The serialized file bytes.
        record_count: Domain records the file was built from (draw
            assignments, items or tickets); 0 for an empty export (#1084).
        row_count: Raw rows over all sheets, header, title and total rows
            included (``ws.max_row``, so an empty sheet counts 1) (#1084).
    """

    filename: str
    content: bytes
    record_count: int = 0
    row_count: int = 0

    @classmethod
    def from_workbook(
        cls, workbook: Workbook, filename: str, *, record_count: int
    ) -> ExportFile:
        """Serialize `workbook` into memory.

        Every string cell is passed through the formula-injection sanitizer
        first (#992), so no export can ship user text as a live formula.

        Args:
            workbook: The finished workbook.
            filename: Download name for the file.
            record_count: Domain records the file was built from.

        Returns:
            The export holding the workbook's xlsx bytes.
        """
        sanitize_workbook(workbook)
        buffer = BytesIO()
        workbook.save(buffer)
        row_count = sum(sheet.max_row for sheet in workbook.worksheets)
        return cls(
            filename=filename,
            content=buffer.getvalue(),
            record_count=record_count,
            row_count=row_count,
        )

    def stream(self) -> BytesIO:
        """Return a fresh, rewound stream over the content, e.g. for ``send_file``."""
        return BytesIO(self.content)
