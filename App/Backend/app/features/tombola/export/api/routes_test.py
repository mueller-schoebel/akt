"""
Tests for the Export Routes.

Verifies the HTTP endpoint for downloading draw results as a ZIP file.
"""

import io
import zipfile
from datetime import date

import openpyxl
import pytest
from flask import g

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item

# Grant test_user the 'reports' permission for every test in this module (AT-165).
pytestmark = pytest.mark.grant_permissions("reports")


def test_export_draws_route_success(client, test_organization, auth_headers, unique_winning_number):
    """Test that GET /api/exports/draws/<year> returns a zip file containing the expected excel files."""
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])

        # Arrange: Create draw result and assignment for year 2024
        donator = Donator(name="Route Spender", email="routespender@test.example.com")
        g.org_session.add(donator)
        g.org_session.commit()

        item = Item(
            name="Route Prize",
            unit_price=10.0,
            quantity=1,
            year=2024,
            raffle_start_day=1,
            raffle_end_day=24,
            donator_id=donator.id,
        )
        g.org_session.add(item)
        g.org_session.commit()

        customer = Customer(first_name="John", last_name="Doe")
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

    # Act: Request the export ZIP with auth headers
    response = client.get("/api/exports/draws/2024", headers=auth_headers)

    # Assert: Verify response is a ZIP file and contains the XLSX files
    assert response.status_code == 200
    assert response.mimetype == "application/zip"
    assert "attachment" in response.headers["Content-Disposition"]
    assert "tombola_2024_exports.zip" in response.headers["Content-Disposition"]

    # Verify zip content
    zip_data = io.BytesIO(response.data)
    with zipfile.ZipFile(zip_data) as zf:
        namelist = zf.namelist()
        assert "tombola_2024_tuerchen.xlsx" in namelist
        assert "tombola_2024_ordnungsamt_vorher.xlsx" in namelist
        assert "tombola_2024_ordnungsamt_nacher.xlsx" in namelist
        assert "tombola_2024_druck_layout.xlsx" in namelist
        assert "tombola_2024_versandliste.xlsx" in namelist


def test_export_types_route_success(client, auth_headers):
    """Test GET /api/exports/draws/<year>/types returns localized list of available exports."""
    response = client.get("/api/exports/draws/2024/types", headers=auth_headers)
    assert response.status_code == 200
    assert response.is_json
    data = response.get_json()
    assert len(data) == 5
    ids = [item["id"] for item in data]
    assert "tuerchen" in ids
    assert "shipping" in ids


def test_export_single_file_route_success(client, test_organization, auth_headers, unique_winning_number):
    """Test GET /api/exports/draws/<year>/<type> returns the single Excel sheet."""
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])

        # Arrange
        donator = Donator(name="Route Spender", email="routespender@test.example.com")
        g.org_session.add(donator)
        g.org_session.commit()

        item = Item(
            name="Route Prize",
            unit_price=10.0,
            quantity=1,
            year=2024,
            raffle_start_day=1,
            raffle_end_day=24,
            donator_id=donator.id,
        )
        g.org_session.add(item)
        g.org_session.commit()

        customer = Customer(first_name="John", last_name="Doe")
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
            status="offen",
        )
        g.org_session.add(assignment)
        g.org_session.commit()

    # Act
    response = client.get("/api/exports/draws/2024/shipping", headers=auth_headers)

    # Assert
    assert response.status_code == 200
    assert (
        response.mimetype
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "attachment" in response.headers["Content-Disposition"]
    assert "tombola_2024_versandliste.xlsx" in response.headers["Content-Disposition"]


@pytest.mark.grant_permissions("customers:write")
def test_export_print_shop_route_success(client, test_organization, auth_headers):
    """GET /api/exports/print-shop/<year> exports exactly the generated (number, claim_secret) pairs.

    End-to-end: bulk-generate then export, asserting the exported file's
    claim_secret values actually match what was generated — this is the
    property that matters (a QR code claiming the wrong ticket would be a
    real, physical-world bug), not just row count or column presence.
    """
    from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
        WinningNumberBulkGenerationService,
    )

    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        generated = WinningNumberBulkGenerationService.generate_blank_numbers(
            g.org_session, year=2030, count=3
        )
        expected_pairs = {(row.number, str(row.claim_secret)) for row in generated}

    response = client.get("/api/exports/print-shop/2030", headers=auth_headers)

    assert response.status_code == 200
    assert (
        response.mimetype
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "tombola_2030_druckerei.xlsx" in response.headers["Content-Disposition"]

    workbook = openpyxl.load_workbook(io.BytesIO(response.data))
    ws = workbook.active
    rows = list(ws.iter_rows(values_only=True))
    assert len(rows) == 4  # header + 3 rows
    assert rows[0] == ("Gewinnnummer", "Claim-Secret", "QR-Code-URL", "QR-Code")

    exported_pairs = {(row[0], row[1]) for row in rows[1:]}
    assert exported_pairs == expected_pairs

    for row in rows[1:]:
        assert row[2] == (
            f"http://localhost:5174/kunde/{test_organization['slug']}/claim/{row[1]}?number={row[0]}"
        )


def test_export_types_without_reports_permission_is_forbidden(
    client, app, test_organization
):
    """Test that a non-admin User with no 'reports' grant gets 403."""
    from flask_jwt_extended import create_access_token

    from app.features.membership.auth.domain.user_model import User

    with app.app_context():
        user = User(
            username="ungranted_reports_user",
            email="ungranted_reports_user@example.com",
            organization_id=test_organization["id"],
        )
        user.set_password("TestPass123!")
        db.session.add(user)
        db.session.commit()

        token = create_access_token(
            identity=str(user.id),
            additional_claims={
                "username": user.username,
                "role": user.role,
                "organization_id": str(user.organization_id),
            },
        )

    response = client.get(
        "/api/exports/draws/2024/types",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


@pytest.mark.grant_permissions("customers:write")
def test_export_print_shop_qr_zip_contains_one_png_per_ticket(client, test_organization, auth_headers):
    """GET /api/exports/print-shop/<year>/qr-zip bundles a PNG QR code for every ticket."""
    from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
        WinningNumberBulkGenerationService,
    )

    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        WinningNumberBulkGenerationService.generate_blank_numbers(g.org_session, year=2041, count=3)

    response = client.get("/api/exports/print-shop/2041/qr-zip", headers=auth_headers)

    assert response.status_code == 200
    assert response.mimetype == "application/zip"
    assert "tombola_2041_qr_codes.zip" in response.headers["Content-Disposition"]
    with zipfile.ZipFile(io.BytesIO(response.data)) as zf:
        assert sorted(zf.namelist()) == ["los_2041_1.png", "los_2041_2.png", "los_2041_3.png"]
        assert zf.read("los_2041_1.png").startswith(b"\x89PNG")


@pytest.mark.grant_permissions("customers:write")
def test_export_print_shop_qr_zip_without_tickets_is_404(client, auth_headers):
    """A year with no tickets yields a specific error instead of an empty ZIP."""
    response = client.get("/api/exports/print-shop/2042/qr-zip", headers=auth_headers)

    assert response.status_code == 404
    assert response.get_json()["error_code"] == "export.no_winning_numbers"


@pytest.fixture
def draw_2024(client, test_organization, unique_winning_number):
    """Create one drawn, shippable prize for 2024 with a named winner (PII in the Versandliste)."""
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        donator = Donator(name="Disk Spender", email="diskspender@test.example.com")
        g.org_session.add(donator)
        g.org_session.commit()
        item = Item(
            name="Disk Prize",
            unit_price=10.0,
            quantity=1,
            year=2024,
            raffle_start_day=1,
            raffle_end_day=24,
            donator_id=donator.id,
        )
        customer = Customer(first_name="Erika", last_name="Musterfrau", street="Weg 1")
        g.org_session.add_all([item, customer])
        g.org_session.commit()
        wn = WinningNumber(customer_id=customer.id, number=unique_winning_number, year=2024)
        draw_result = DrawResult(year=2024)
        g.org_session.add_all([wn, draw_result])
        g.org_session.commit()
        g.org_session.add(
            DrawAssignment(
                draw_result_id=draw_result.id,
                item_id=item.id,
                winning_number=wn.number,
                draw_date=date(2024, 12, 1),
                quantity=1,
                status="offen",
            )
        )
        g.org_session.commit()


@pytest.fixture
def shared_export_dir(tmp_path, monkeypatch):
    """Point the instance export directory at an empty temp dir and return it.

    AT-372: anything a route leaves there is a file every organization's
    request shares under a fixed name — another org's concurrent export of
    the same year could overwrite it before it's streamed back.
    """
    monkeypatch.setattr(
        "app.features.tombola.export.domain.services.get_output_dir", lambda: str(tmp_path)
    )
    return tmp_path


@pytest.mark.grant_permissions("customers:write")
def test_print_shop_export_never_touches_the_shared_export_dir(
    client, test_organization, auth_headers, shared_export_dir
):
    """The claim-secret sheet is built in memory, never written to the shared directory."""
    from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
        WinningNumberBulkGenerationService,
    )

    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        WinningNumberBulkGenerationService.generate_blank_numbers(g.org_session, year=2043, count=2)

    response = client.get("/api/exports/print-shop/2043", headers=auth_headers)

    assert response.status_code == 200
    assert list(shared_export_dir.iterdir()) == []


@pytest.mark.parametrize(
    "url", ["/api/exports/draws/2024", "/api/exports/draws/2024/shipping"]
)
def test_draw_exports_never_touch_the_shared_export_dir(
    client, auth_headers, draw_2024, shared_export_dir, url
):
    """Draw sheets (incl. the Versandliste with winner names/addresses) are streamed from memory."""
    response = client.get(url, headers=auth_headers)

    assert response.status_code == 200
    assert list(shared_export_dir.iterdir()) == []
