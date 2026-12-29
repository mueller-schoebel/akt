"""``export.created`` for the per-ticket QR code (#1084, SD-08: enumeration of claim secrets over ids)."""

from unittest import mock

import pytest
from flask import g

from app import db
from app.core.config.constants import LOG_EVENT_EXPORT_CREATED
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
    WinningNumberBulkGenerationService,
)
from app.features.membership.organization.domain.usage_event_model import UsageEvent
from app.features.tombola.export.domain import export_audit

YEAR = 2045


@pytest.fixture
def ticket(client, test_organization):
    """One blank ticket for YEAR; returns ``(id, claim_secret)``."""
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        [row] = WinningNumberBulkGenerationService.generate_blank_numbers(
            g.org_session, year=YEAR, count=1
        )
        return row.id, str(row.claim_secret)


def _events(caplog):
    return [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_EXPORT_CREATED]


@pytest.mark.grant_permissions("customers")
@pytest.mark.parametrize(
    ("query", "export_type", "usage_events"),
    [("", "ticket_qr", 1), ("?format=svg&download=0", "ticket_qr_preview", 0)],
)
def test_qr_emits_event_without_secret_or_number(
    client, auth_headers, test_user, test_organization, ticket, caplog, query, export_type, usage_events
):
    ticket_id, claim_secret = ticket
    with caplog.at_level("INFO"):
        response = client.get(f"/api/customers/winning-numbers/{ticket_id}/qr{query}", headers=auth_headers)

    assert response.status_code == 200
    [record] = _events(caplog)
    assert record.export_type == export_type
    assert record.record_count == 1
    assert record.year == YEAR
    assert (record.subject_type, record.subject_id) == ("winning_number", str(ticket_id))
    assert record.actor_id == str(test_user["id"])
    assert record.principal_type == "user"
    assert record.organization_id == str(test_organization["id"])
    assert record.client_ip == "127.0.0.1"
    dumped = str(record.__dict__)
    assert claim_secret not in dumped
    assert f"los_{YEAR}_1" not in dumped
    with client.application.app_context():
        assert db.session.query(UsageEvent).filter_by(event_type="export.created").count() == usage_events


@pytest.mark.grant_permissions("customers")
def test_failed_qr_request_emits_no_event(client, auth_headers, ticket, caplog):
    ticket_id, _ = ticket
    with caplog.at_level("INFO"):
        unknown = client.get("/api/customers/winning-numbers/999999/qr", headers=auth_headers)
        bad_format = client.get(f"/api/customers/winning-numbers/{ticket_id}/qr?format=gif", headers=auth_headers)

    assert (unknown.status_code, bad_format.status_code) == (404, 400)
    assert _events(caplog) == []


@pytest.mark.grant_permissions("customers:read")
def test_qr_without_customers_write_emits_no_event(client, auth_headers, ticket, caplog):
    """Claim secrets need ``customers:write``: a read-only grant gets 403 and no event."""
    ticket_id, _ = ticket
    with caplog.at_level("INFO"):
        response = client.get(f"/api/customers/winning-numbers/{ticket_id}/qr", headers=auth_headers)

    assert response.status_code == 403
    assert _events(caplog) == []


@pytest.mark.grant_permissions("customers")
def test_broken_logger_does_not_change_the_image(client, auth_headers, ticket, caplog):
    ticket_id, _ = ticket
    url = f"/api/customers/winning-numbers/{ticket_id}/qr"
    expected = client.get(url, headers=auth_headers)
    with (
        mock.patch.object(export_audit, "_write", side_effect=RuntimeError("broken logger")),
        caplog.at_level("INFO"),
    ):
        response = client.get(url, headers=auth_headers)

    assert response.status_code == expected.status_code == 200
    assert response.data == expected.data
    assert response.headers["Content-Disposition"] == expected.headers["Content-Disposition"]
    assert any(getattr(r, "failed_event", None) == LOG_EVENT_EXPORT_CREATED for r in caplog.records)
