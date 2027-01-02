"""Tests for the currency-aware Excel export generators (AT-200)."""

from flask import g
from openpyxl import load_workbook

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.export.domain.export_generators import (
    export_ordnungsamt_vorher,
)
from app.features.tombola.item.domain.item_model import Item


class TestCurrencyAwareFormatting:
    """Test cases for currency-aware headers/number formats (AT-200)."""

    def test_ordnungsamt_vorher_uses_the_given_currency_symbol(self, app, test_organization):
        """The header and number_format reflect a non-EUR currency."""
        with app.app_context(), app.test_request_context("/"):
            g.org_session = get_org_session(test_organization["id"])

            donator = Donator(name="Test Spender", email="spender@test.example.com")
            g.org_session.add(donator)
            g.org_session.commit()

            item = Item(
                name="Test Prize",
                unit_price=50.0,
                quantity=1,
                year=2026,
                raffle_start_day=1,
                raffle_end_day=24,
                donator_id=donator.id,
            )
            g.org_session.add(item)
            g.org_session.commit()

            export_file = export_ordnungsamt_vorher(2026, currency="USD")
            wb = load_workbook(export_file.stream())
            ws = wb.active
            assert "$" in ws["D1"].value
            assert ws["D2"].number_format.startswith('"$"')



class TestDruckLayoutDonatorColumns:
    """Druck-Layout lists the donor's website and embeds its logo; Ordnungsamt-vorher does not."""

    def test_druck_layout_includes_website_and_logo(self, app, tmp_path, test_organization):
        """Website lands in column D; a raster logo is embedded in column E."""
        from datetime import date
        from types import SimpleNamespace
        from unittest.mock import patch

        from PIL import Image as PILImage

        from app.features.tombola.export.domain.export_generators_layout import (
            export_druck_layout,
        )

        with app.app_context(), app.test_request_context("/"):
            logo_file = tmp_path / "logo.png"
            PILImage.new("RGB", (200, 100), "red").save(logo_file)
            donator = SimpleNamespace(id=1, website_url="https://example.org", logo_path="x/1.png")
            assignment = SimpleNamespace(
                draw_date=date(2026, 12, 1),
                quantity=1,
                item=SimpleNamespace(name="Prize", donator=donator),
            )
            with patch(
                "app.features.tombola.export.domain.donator_logo_image."
                "DonatorLogoService.get_logo_path",
                return_value=str(logo_file),
            ):
                export_file = export_druck_layout([assignment], 2026)
            ws = load_workbook(export_file.stream()).active
            assert ws["D1"].value == "Website"
            assert ws["D2"].value == "https://example.org"
            assert len(ws._images) == 1
