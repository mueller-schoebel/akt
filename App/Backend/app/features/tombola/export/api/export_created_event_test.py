"""``export.created`` on the year exports: draws ZIP, draw sheet, print-shop sheet, QR ZIP (#1084, SD-08)."""

import io
import zipfile
from datetime import date
from unittest import mock

import pytest
from flask import g

from app import db
from app.core.config.constants import LOG_EVENT_EXPORT_CREATED
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
    WinningNumberBulkGenerationService,
)
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.usage_event_model import UsageEvent
from app.features.membership.organization.domain.usage_event_service import (
    EVENT_EXPORT_CREATED,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.export.domain import export_audit
from app.features.tombola.export.domain.services import DRAW_SHEET_TYPES
from app.features.tombola.item.domain.item_model import Item

PII = ("Erika", "Musterfrau", "Weg 1", "Audit Spender", "audit@spender.example", "Audit Prize")
QR_YEAR = 2043


def _events(caplog):
    return [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_EXPORT_CREATED]


def _usage_years(client):
    """The years of all stored export usage events."""
    with client.application.app_context():
        rows = db.session.query(UsageEvent).filter_by(event_type=EVENT_EXPORT_CREATED).all()
        return [row.year for row in rows]


def _assert_ids_only(record, test_user, test_organization, export_type):
    assert record.export_type == export_type
    assert record.actor_id == str(test_user["id"])
    assert record.principal_type == "user"
    assert record.organization_id == str(test_organization["id"])
    assert record.client_ip == "127.0.0.1"
    dumped = str(record.__dict__)
    for secret in (*PII, test_organization["slug"], ".xlsx", ".zip"):
        assert secret not in dumped


@pytest.fixture
def draw_2024(client, test_organization, unique_winning_number):
    """One drawn prize for 2024 with a named winner (PII in the Versandliste)."""
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = session = get_org_session(test_organization["id"])
        donator = Donator(name="Audit Spender", email="audit@spender.example")
        customer = Customer(first_name="Erika", last_name="Musterfrau", street="Weg 1")
        session.add_all([donator, customer])
        session.commit()
        item = Item(
            name="Audit Prize", unit_price=10.0, quantity=1, year=2024,
            raffle_start_day=1, raffle_end_day=24, donator_id=donator.id,
        )
        wn = WinningNumber(customer_id=customer.id, number=unique_winning_number, year=2024)
        draw_result = DrawResult(year=2024)
        session.add_all([item, wn, draw_result])
        session.commit()
        session.add(
            DrawAssignment(
                draw_result_id=draw_result.id, item_id=item.id, winning_number=wn.number,
                draw_date=date(2024, 12, 1), quantity=1, status="offen",
            )
        )
        session.commit()


@pytest.fixture
def tickets(client, test_organization):
    """Three blank tickets for QR_YEAR; returns their claim secrets."""
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        rows = WinningNumberBulkGenerationService.generate_blank_numbers(
            g.org_session, year=QR_YEAR, count=3
        )
        return [str(row.claim_secret) for row in rows]


@pytest.mark.grant_permissions("reports")
def test_draws_zip_counts_the_records_once(
    client, auth_headers, test_user, test_organization, draw_2024, caplog
):
    """Five sheets over one drawn prize: record_count 1 (not summed), row_count sums the files."""
    with caplog.at_level("INFO"):
        response = client.get("/api/exports/draws/2024", headers=auth_headers)

    assert response.status_code == 200
    [record] = _events(caplog)
    _assert_ids_only(record, test_user, test_organization, "draws_zip")
    assert (record.year, record.variant, record.record_count) == (2024, None, 1)
    assert record.row_count > 5


@pytest.mark.grant_permissions("reports")
@pytest.mark.parametrize("variant", sorted(DRAW_SHEET_TYPES))
def test_every_draw_sheet_type_emits_its_variant(
    client, auth_headers, test_user, test_organization, draw_2024, caplog, variant
):
    """DRAW_SHEET_TYPES (the event's allow-list) matches what the route really serves."""
    with caplog.at_level("INFO"):
        response = client.get(f"/api/exports/draws/2024/{variant}", headers=auth_headers)

    assert response.status_code == 200
    [record] = _events(caplog)
    _assert_ids_only(record, test_user, test_organization, "draw_sheet")
    assert (record.year, record.variant, record.record_count) == (2024, variant, 1)
    assert record.row_count >= 2


@pytest.mark.grant_permissions("reports")
def test_empty_draw_sheet_counts_zero_records(
    client, auth_headers, test_organization, caplog
):
    """A draw without assignments: record_count 0, row_count still counts the header."""
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        g.org_session.add(DrawResult(year=2046))
        g.org_session.commit()

    with caplog.at_level("INFO"):
        response = client.get("/api/exports/draws/2046/tuerchen", headers=auth_headers)

    assert response.status_code == 200
    [record] = _events(caplog)
    assert (record.record_count, record.row_count) == (0, 1)


@pytest.mark.grant_permissions("reports", "customers:write")
@pytest.mark.parametrize(
    ("url", "export_type", "rows"),
    [(f"/api/exports/print-shop/{QR_YEAR}", "print_shop", 4),  # header + 3 rows
     (f"/api/exports/print-shop/{QR_YEAR}/qr-zip", "print_shop_qr_zip", None)],
)
def test_print_shop_exports_emit_event_without_secrets(
    client, auth_headers, test_user, test_organization, tickets, caplog, url, export_type, rows
):
    """The same 3 tickets give the same record_count in the sheet and the QR ZIP."""
    with caplog.at_level("INFO"):
        response = client.get(url, headers=auth_headers)

    assert response.status_code == 200
    [record] = _events(caplog)
    _assert_ids_only(record, test_user, test_organization, export_type)
    assert (record.record_count, record.row_count) == (3, rows)
    assert record.year == QR_YEAR
    assert _usage_years(client) == [QR_YEAR]
    for secret in tickets:
        assert secret not in str(record.__dict__)


@pytest.mark.grant_permissions("reports", "customers:write")
def test_empty_print_shop_sheet_counts_zero_records(client, auth_headers, caplog):
    with caplog.at_level("INFO"):
        response = client.get("/api/exports/print-shop/2047", headers=auth_headers)

    assert response.status_code == 200
    [record] = _events(caplog)
    assert (record.export_type, record.record_count, record.row_count) == ("print_shop", 0, 1)


@pytest.mark.grant_permissions("reports", "customers:write")
@pytest.mark.parametrize(
    "url", ["/api/exports/draws/2024/unknown_type", "/api/exports/print-shop/2044/qr-zip"]
)
def test_failed_export_emits_no_event(client, auth_headers, caplog, url):
    with caplog.at_level("INFO"):
        response = client.get(url, headers=auth_headers)

    assert response.status_code == 404
    assert _events(caplog) == []
    assert _usage_years(client) == []


@pytest.mark.parametrize(
    "url",
    ["/api/exports/draws/2024", "/api/exports/draws/2024/shipping",
     f"/api/exports/print-shop/{QR_YEAR}", f"/api/exports/print-shop/{QR_YEAR}/qr-zip"],
)
def test_forbidden_export_emits_no_event(client, auth_headers, caplog, url):
    """``test_user`` without grants gets 403 and no event."""
    with caplog.at_level("INFO"):
        response = client.get(url, headers=auth_headers)

    assert response.status_code == 403
    assert _events(caplog) == []
    assert _usage_years(client) == []


@pytest.mark.grant_permissions("reports", "customers:write")
@pytest.mark.parametrize(
    "url",
    ["/api/exports/draws/2024", "/api/exports/draws/2024/shipping",
     f"/api/exports/print-shop/{QR_YEAR}", f"/api/exports/print-shop/{QR_YEAR}/qr-zip"],
)
def test_broken_logger_does_not_change_the_response(
    client, auth_headers, draw_2024, tickets, caplog, url
):
    """The file is built before the event; a failing event write must not touch the download."""
    expected = client.get(url, headers=auth_headers)
    with (
        mock.patch.object(export_audit, "_write", side_effect=RuntimeError("broken logger")),
        caplog.at_level("INFO"),
    ):
        response = client.get(url, headers=auth_headers)

    assert response.status_code == expected.status_code == 200
    assert response.mimetype == expected.mimetype
    assert response.headers["Content-Disposition"] == expected.headers["Content-Disposition"]
    if response.mimetype == "application/zip":
        names = zipfile.ZipFile(io.BytesIO(response.data)).namelist()
        assert names == zipfile.ZipFile(io.BytesIO(expected.data)).namelist()
    assert any(getattr(r, "failed_event", None) == LOG_EVENT_EXPORT_CREATED for r in caplog.records)
