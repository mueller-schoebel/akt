"""
Tests for the Export Service.

Verifies the generation of Excel workbooks for tombola draws, sheet structures,
data formatting, and error validation.
"""

import contextlib
import os
from datetime import date, datetime

import pytest
from flask import g
from openpyxl import load_workbook

from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import ValidationError
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
    WinningNumberBulkGenerationService,
)
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import mark_superseded
from app.features.tombola.export.domain.export_file import ExportFile
from app.features.tombola.export.domain.services import (
    export_draws_to_excel,
    export_print_shop_to_excel,
    export_single_draw_to_excel,
    get_output_dir,
    purge_stale_export_files,
    write_export_files,
)
from app.features.tombola.item.domain.item_model import Item


class TestPurgeStaleExportFiles:
    """Test cases for purge_stale_export_files (DSGVO-17-02)."""

    def test_deletes_files_older_than_the_threshold(self, app):
        """A file older than max_age_hours is deleted."""
        with app.app_context(), app.test_request_context("/"):
            out_dir = get_output_dir()
            stale_path = os.path.join(out_dir, "stale_test_export.xlsx")
            with open(stale_path, "w") as f:
                f.write("stale")
            old_time = os.path.getmtime(stale_path) - 25 * 3600
            os.utime(stale_path, (old_time, old_time))

            try:
                deleted = purge_stale_export_files(max_age_hours=24)

                assert deleted >= 1
                assert not os.path.exists(stale_path)
            finally:
                with contextlib.suppress(FileNotFoundError):
                    os.remove(stale_path)

    def test_keeps_files_within_the_threshold(self, app):
        """A recently-written file is left in place."""
        with app.app_context(), app.test_request_context("/"):
            out_dir = get_output_dir()
            fresh_path = os.path.join(out_dir, "fresh_test_export.xlsx")
            with open(fresh_path, "w") as f:
                f.write("fresh")

            try:
                purge_stale_export_files(max_age_hours=24)

                assert os.path.exists(fresh_path)
            finally:
                os.remove(fresh_path)


def test_write_export_files_saves_each_export_under_its_filename(tmp_path):
    """The CLI helper writes the in-memory bytes to the given directory."""
    files = [ExportFile("a.xlsx", b"one"), ExportFile("b.xlsx", b"two")]

    paths = write_export_files(files, str(tmp_path))

    assert paths == [str(tmp_path / "a.xlsx"), str(tmp_path / "b.xlsx")]
    assert (tmp_path / "b.xlsx").read_bytes() == b"two"


def test_export_draws_no_draw_raises_value_error(app, test_organization):
    """Test that ValueError is raised if no draw exists for the year."""
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])

        with pytest.raises(ValueError, match="No draw result found"):
            export_draws_to_excel(year=2024)


def test_export_draws_to_excel_success(
    app, test_organization, test_user, unique_winning_number
):
    """Test successful export of draws to Excel, verifying file contents and structure."""
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])

        # 1. Arrange: Setup donator, item, customer, winning number, draw result, and draw assignment
        donator = Donator(name="Test Spender", email="spender@test.example.com")
        g.org_session.add(donator)
        g.org_session.commit()

        item = Item(
            name="Test Prize",
            notes="Prize Notes",
            unit_price=50.0,
            quantity=1,
            year=2024,
            raffle_start_day=1,
            raffle_end_day=24,
            donator_id=donator.id,
        )
        g.org_session.add(item)
        g.org_session.commit()

        customer = Customer(
            first_name="Max",
            last_name="Mustermann",
            email="max@test.example.com",
            street="Hauptstr 1",
            city="Berlin",
            postal_code="10115",
        )
        g.org_session.add(customer)
        g.org_session.commit()

        wn = WinningNumber(
            customer_id=customer.id, number=unique_winning_number, year=2024
        )
        g.org_session.add(wn)
        g.org_session.commit()

        draw_result = DrawResult(year=2024)
        g.org_session.add(draw_result)
        g.org_session.commit()

        assignment = DrawAssignment(
            draw_result_id=draw_result.id,
            item_id=item.id,
            winning_number=wn.number,
            draw_date=date(2024, 12, 1),
            quantity=1,
            status="bereit",
        )
        g.org_session.add(assignment)
        g.org_session.commit()

        # 2. Act: Run the export service
        files = export_draws_to_excel(year=2024)

        # 3. Assert: Check output structure and sheets
        assert len(files) == 5

        # Every sheet is non-empty and nothing is written to the shared export dir (AT-372)
        assert all(export_file.content for export_file in files)

        # Verify sheets inside each file
        # File 1: Türchen-Liste
        wb1 = load_workbook(files[0].stream())
        assert "Türchen-Liste" in wb1.sheetnames
        ws1 = wb1["Türchen-Liste"]
        assert ws1.cell(row=1, column=1).value == "Datum"
        assert ws1.cell(row=1, column=2).value == "Preis"
        assert ws1.cell(row=1, column=3).value == "Gewinnnummer"
        assert ws1.cell(row=2, column=2).value == "Test Prize"
        assert ws1.cell(row=2, column=3).value == wn.number

        # File 2: Ordnungsamt-vorher
        wb2 = load_workbook(files[1].stream())
        assert "Ordnungsamt-vorher" in wb2.sheetnames
        ws2 = wb2["Ordnungsamt-vorher"]
        assert ws2.cell(row=1, column=1).value == "Spender"
        assert ws2.cell(row=1, column=2).value == "Preis"
        assert ws2.cell(row=2, column=1).value == "Test Spender"
        assert ws2.cell(row=2, column=2).value == "Test Prize"
        assert ws2.cell(row=2, column=3).value == 1  # quantity

        # File 3: Ordnungsamt-Nacher
        wb3 = load_workbook(files[2].stream())
        assert "Ordnungsamt-Nacher" in wb3.sheetnames
        ws3 = wb3["Ordnungsamt-Nacher"]
        assert ws3.cell(row=1, column=1).value == "Tag"
        assert ws3.cell(row=1, column=2).value == "Preis"
        assert ws3.cell(row=2, column=2).value == "Test Prize"
        assert ws3.cell(row=2, column=3).value == "Test Spender"
        # Verify corrected logic values: status is "bereit" (not "verteilt"), so price_not is 50.0 and price_abgeholt is 0.0
        assert ws3.cell(row=2, column=4).value == 0.0
        assert ws3.cell(row=2, column=5).value == 50.0
        # Verify corrected totals alignment
        assert ws3.cell(row=3, column=3).value == "Gesamt abgeholt"
        assert ws3.cell(row=3, column=4).value == 0.0
        assert ws3.cell(row=3, column=5).value is None
        assert ws3.cell(row=4, column=3).value == "Gesamt nicht abgeholt"
        assert ws3.cell(row=4, column=4).value is None
        assert ws3.cell(row=4, column=5).value == 50.0

        # File 4: Druck-Layout
        wb4 = load_workbook(files[3].stream())
        assert "Druck-Layout" in wb4.sheetnames
        ws4 = wb4["Druck-Layout"]
        assert ws4.cell(row=1, column=1).value == "Tag"
        assert ws4.cell(row=1, column=2).value == "Preis"
        assert ws4.cell(row=1, column=3).value == "Preis Anzahl"
        assert ws4.cell(row=2, column=2).value == "Test Prize"
        assert ws4.cell(row=2, column=3).value == 1

        # File 5: Versandliste
        assert files[4].filename == "tombola_2024_versandliste.xlsx"
        wb5 = load_workbook(files[4].stream())
        assert "Versand" in wb5.sheetnames
        ws5 = wb5["Versand"]
        assert ws5.cell(row=1, column=1).value == "Gewinn"
        assert ws5.cell(row=1, column=2).value == "Spender"
        assert ws5.cell(row=1, column=3).value == "Gewinnnummer"
        assert ws5.cell(row=1, column=4).value == "Gewinner"
        assert ws5.cell(row=1, column=5).value == "Adresse"
        assert ws5.cell(row=2, column=1).value == "Test Prize"
        assert ws5.cell(row=2, column=4).value == "Max Mustermann"


def test_export_print_shop_to_excel_qr_url_includes_winning_number(
    app, test_organization
):
    """The QR-Code-URL column embeds the winning number, not just the secret.

    HAP-22 made claiming require both the claim_secret and the winning
    number, but the print-shop export's QR-code URL only encoded the
    secret — scanning it would land on the manual-entry form instead of
    claiming automatically. The URL must carry both so scanning stays a
    one-step action.
    """
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        rows = WinningNumberBulkGenerationService.generate_blank_numbers(
            g.org_session, year=2033, count=1
        )
        wn = rows[0]

        export_file = export_print_shop_to_excel(
            year=2033, org_slug=test_organization["slug"]
        )

        assert export_file.filename == "tombola_2033_druckerei.xlsx"
        wb = load_workbook(export_file.stream())
        ws = wb["Druckerei-Export"]
        assert ws.cell(row=1, column=3).value == "QR-Code-URL"
        qr_code_url = ws.cell(row=2, column=3).value
        assert qr_code_url.endswith(f"/claim/{wn.claim_secret}?number={wn.number}")


def test_export_print_shop_to_excel_embeds_a_scannable_qr_image(app, test_organization):
    """A rendered QR image is embedded per row, not just the URL as text (HAP-48).

    A print operator can't scan a text cell — the QR-Code-URL column alone
    (already covered above) isn't enough to actually print scannable
    tickets.
    """
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        WinningNumberBulkGenerationService.generate_blank_numbers(
            g.org_session, year=2034, count=2
        )

        export_file = export_print_shop_to_excel(
            year=2034, org_slug=test_organization["slug"]
        )

        wb = load_workbook(export_file.stream())
        ws = wb["Druckerei-Export"]
        assert ws.cell(row=1, column=4).value == "QR-Code"
        # openpyxl only exposes embedded images via the private _images list;
        # there is no public API for reading an already-saved image anchor.
        assert len(ws._images) == 2


def test_export_print_shop_to_excel_rejects_localhost_base_url_outside_dev(
    app, test_organization
):
    """The export refuses to run with a localhost base URL outside DEBUG/TESTING.

    This is the guard against shipping dead QR codes to a print shop: if an
    operator deploys without setting PUBLIC_APP_BASE_URL, this must fail
    loudly rather than silently produce unusable URLs.
    """
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        WinningNumberBulkGenerationService.generate_blank_numbers(
            g.org_session, year=2031, count=1
        )

        original_testing = app.config.get("TESTING")
        original_debug = app.config.get("DEBUG")
        app.config["TESTING"] = False
        app.config["DEBUG"] = False
        try:
            with pytest.raises(ValidationError) as exc_info:
                export_print_shop_to_excel(year=2031, org_slug=test_organization["slug"])
            assert (
                exc_info.value.error_code == "export.public_base_url_not_configured"
            )
        finally:
            app.config["TESTING"] = original_testing
            app.config["DEBUG"] = original_debug


def test_export_print_shop_to_excel_rejects_empty_base_url_outside_dev(
    app, test_organization
):
    """The export also refuses an unset/empty PUBLIC_APP_BASE_URL, not just localhost.

    An empty base URL contains no "localhost" substring, so the guard must
    check for it explicitly or it would silently pass and ship dead QR codes.
    """
    with app.app_context(), app.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        WinningNumberBulkGenerationService.generate_blank_numbers(
            g.org_session, year=2032, count=1
        )

        original_testing = app.config.get("TESTING")
        original_debug = app.config.get("DEBUG")
        original_base_url = app.config.get("PUBLIC_APP_BASE_URL")
        app.config["TESTING"] = False
        app.config["DEBUG"] = False
        app.config["PUBLIC_APP_BASE_URL"] = ""
        try:
            with pytest.raises(ValidationError) as exc_info:
                export_print_shop_to_excel(year=2032, org_slug=test_organization["slug"])
            assert (
                exc_info.value.error_code == "export.public_base_url_not_configured"
            )
        finally:
            app.config["TESTING"] = original_testing
            app.config["DEBUG"] = original_debug
            app.config["PUBLIC_APP_BASE_URL"] = original_base_url


@pytest.mark.parametrize(
    ("sheet", "column", "expected"),
    [("ordnungsamt_vorher", 6, "2024-12-02"), ("tuerchen", 3, 8)],
)
def test_sheets_use_only_the_current_draw(app, test_organization, sheet, column, expected):
    """Draw days and winners of a superseded draw are in no sheet."""
    with app.app_context(), app.test_request_context("/"):
        session = g.org_session = get_org_session(test_organization["id"])
        donator = Donator(name="Test Spender")
        session.add(donator)
        session.flush()
        item = Item(
            name="Test Prize", unit_price=5, quantity=1, year=2024, donator_id=donator.id
        )
        session.add(item)
        for number, day in ((7, 1), (8, 2)):
            mark_superseded(session, 2024)
            draw = DrawResult(year=2024, draw_at=datetime(2024, 11, 1))
            session.add(draw)
            session.flush()
            session.add(
                DrawAssignment(
                    draw_result_id=draw.id,
                    item_id=item.id,
                    winning_number=number,
                    draw_date=date(2024, 12, day),
                )
            )
        session.commit()

        sheet_rows = load_workbook(export_single_draw_to_excel(2024, sheet).stream()).active

        assert sheet_rows.cell(row=2, column=column).value == expected
        session.close()
