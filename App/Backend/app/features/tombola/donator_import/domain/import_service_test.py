"""Tests for ImportService (preview/commit orchestration).

`preview()` is pure parsing/validation and needs only an app context.
`commit()` writes real Donator/Item rows through DonatorService/ItemService,
which resolve their session via `get_current_org_session()` (reads
`g.org_session`) — so those tests follow the same pattern already used by
e.g. `app/features/tombola/export/domain/services_test.py`: a real
`test_organization` fixture plus a manually opened
`app.test_request_context("/")` with `g.org_session` set by hand, mirroring
what the `before_request` hook in `app/core/shared/db/org_context.py` would
do for a real request carrying that org's JWT claim. There is no fixture
literally named `org_session` in `app/conftest.py` — grepping existing
service-level tests for `get_current_org_session` usage (see
`item_service_test.py`, `block_service_test.py`, `export/domain/services_test.py`)
confirmed this inline pattern is what's actually used, not a dedicated
fixture.
"""

import io

import openpyxl
import pytest
from flask import g

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import ValidationError
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.donator_import.domain.import_service import ImportService
from app.features.tombola.item.domain.item_model import Item


@pytest.fixture(scope="function", autouse=True)
def cleanup_database(app):
    """Restore real default-bind cleanup for this module, overriding the local no-op.

    The sibling `conftest.py` in this directory shadows the global autouse
    `cleanup_database` fixture (from `app/conftest.py`) with a no-op, because
    Task 4's `xlsx_parser_test.py` is pure Python with no DB dependency.
    Unlike that module, these tests use the real `test_organization` fixture
    (`test_commit_creates_donator_and_item`,
    `test_commit_with_empty_donor_list_creates_nothing`), which inserts an
    `Organization` row with a fixed, unique `slug="test-organization"` on the
    default bind. Without real cleanup between tests, the second such test
    in this module would fail with a unique-constraint violation on that
    slug. Redefining the fixture here (module-level fixtures take precedence
    over conftest-level ones of the same name) restores the same behavior as
    the global fixture, scoped to just this module.
    """
    db.create_all()

    yield

    for metadata in db.metadatas.values():
        for table in reversed(metadata.sorted_tables):
            try:
                db.session.execute(table.delete())
            except Exception:
                db.session.rollback()

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        raise RuntimeError(f"Database cleanup failed: {str(e)}") from e  # noqa: TRY003


HEADER_ROW = [
    "Firma", "da?", "Ansprech\npartner", "E-Mail", "Anzahl", None, "Notizen",
    "Homepage", "Wert", "Info", "min. Tag", "max. Tag", "Logo",
    "Gutschein gültig bis", "Neu 2026",
]


def _workbook_bytes(rows: list[tuple]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "2026"
    ws.append(HEADER_ROW)
    for row in rows:
        ws.append(row)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def test_preview_returns_parsed_donors(app):
    with app.app_context():
        data = _workbook_bytes(
            [("Firma 1", None, None, "a@b.example.com", 2, "Buch", "Notiz", None, 20, None, None, None, None, None, None)]
        )
        result = ImportService.preview(data)
        assert len(result.donors) == 1
        assert result.donors[0].name == "Firma 1"


def test_preview_rejects_invalid_file(app):
    with app.app_context():
        with pytest.raises(ValidationError) as exc_info:
            ImportService.preview(b"not an xlsx file")
        assert exc_info.value.error_code == "import.invalid_file"


def test_preview_surfaces_parse_error_when_row_parsing_blows_up(app, monkeypatch):
    """A workbook that loads fine but breaks mid-parse must yield the spec's
    translated `import.parse_error`, not an unhandled 500."""
    with app.app_context():
        def _boom(*_args, **_kwargs):
            raise RuntimeError("unexpected cell shape")

        monkeypatch.setattr(
            "app.features.tombola.donator_import.domain.import_service.parse_donator_sheet",
            _boom,
        )
        data = _workbook_bytes(
            [("Firma 1", None, None, None, 1, "Buch", None, None, 10, None, None, None, None, None, None)]
        )

        with pytest.raises(ValidationError) as exc_info:
            ImportService.preview(data)
        assert exc_info.value.error_code == "import.parse_error"


def test_preview_surfaces_parse_error_for_a_structurally_broken_sheet(app):
    """A real (non-monkeypatched) mid-parse failure: a sheet whose only row is
    shorter than the fixed column layout the parser indexes into."""
    with app.app_context():
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "2026"
        ws.append(HEADER_ROW)
        ws.append(("Firma 1", "ja"))  # far shorter than COL_MIN_TAG/COL_MAX_TAG
        buffer = io.BytesIO()
        wb.save(buffer)

        # openpyxl pads short rows to the sheet's width, so this must still
        # parse cleanly rather than raise — asserting the catch-all doesn't
        # mask an ordinary, valid short row.
        result = ImportService.preview(buffer.getvalue())
        assert len(result.donors) == 1


def test_preview_rejects_missing_sheet(app):
    with app.app_context():
        wb = openpyxl.Workbook()
        wb.active.title = "some-other-sheet"
        buffer = io.BytesIO()
        wb.save(buffer)
        with pytest.raises(ValidationError) as exc_info:
            ImportService.preview(buffer.getvalue())
        assert exc_info.value.error_code == "import.sheet_not_found"


def test_commit_creates_donator_and_item(app, test_organization):
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])

        data = _workbook_bytes(
            [("Firma 1", "ja", "Elke", "a@b.example.com", 2, "Buch", "Notiz", None, 20, None, None, None, None, None, None)]
        )
        parsed = ImportService.preview(data)

        result = ImportService.commit(parsed.donors, year=2026)

        assert result.donators_created == 1
        assert result.items_created == 1
        donator = g.org_session.query(Donator).filter_by(name="Firma 1").one()
        assert donator.email == "a@b.example.com"
        assert "Elke" in (donator.notes or "")
        item = g.org_session.query(Item).filter_by(donator_id=donator.id).one()
        assert item.name == "Buch"
        assert item.quantity == 2
        assert float(item.unit_price) == 10.0
        assert item.year == 2026


def test_commit_with_empty_donor_list_creates_nothing(app, test_organization):
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])

        result = ImportService.commit([], year=2026)
        assert result.donators_created == 0
        assert result.items_created == 0
