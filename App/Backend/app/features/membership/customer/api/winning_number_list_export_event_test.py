"""``export.created`` for the ticket list, which hands out one claim URL per row."""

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

YEAR = 2048
URL = f"/api/customers/winning-numbers?year={YEAR}"


@pytest.fixture
def claim_secrets(client, test_organization):
    """Three blank tickets for YEAR; returns their claim secrets."""
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        rows = WinningNumberBulkGenerationService.generate_blank_numbers(
            g.org_session, year=YEAR, count=3
        )
        return [str(row.claim_secret) for row in rows]


def _events(caplog):
    return [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_EXPORT_CREATED]


@pytest.mark.grant_permissions("customers")
@pytest.mark.parametrize(
    ("query", "record_count"),
    [("", 3), ("&per_page=2", 2), ("&per_page=2&page=2", 1), ("&status=assigned", 0)],
)
def test_list_emits_one_event_with_the_rows_of_the_page(
    client, auth_headers, test_user, test_organization, claim_secrets, caplog, query, record_count
):
    with caplog.at_level("INFO"):
        response = client.get(URL + query, headers=auth_headers)

    assert response.status_code == 200
    assert len(response.get_json()["winning_numbers"]) == record_count
    [record] = _events(caplog)
    assert (record.export_type, record.record_count) == ("ticket_list", record_count)
    assert (record.year, record.row_count) == (YEAR, None)
    assert (record.subject_type, record.subject_id) == (None, None)
    assert record.actor_id == str(test_user["id"])
    assert record.principal_type == "user"
    assert record.organization_id == str(test_organization["id"])
    assert record.client_ip == "127.0.0.1"
    dumped = str(record.__dict__)
    for secret in (*claim_secrets, test_organization["slug"]):
        assert secret not in dumped


@pytest.mark.grant_permissions("customers")
@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("", (1, 50, False, False)),
        ("&page=2&per_page=2", (2, 2, False, False)),
        ("&status=all&search=%20", (1, 50, False, False)),
        ("&status=unassigned", (1, 50, False, True)),
        ("&search=needle-4711", (1, 50, True, False)),
    ],
)
def test_list_event_tells_the_page_and_which_filters_were_set(
    client, auth_headers, claim_secrets, caplog, query, expected
):
    with caplog.at_level("INFO"):
        response = client.get(URL + query, headers=auth_headers)

    assert response.status_code == 200
    [record] = _events(caplog)
    assert (record.page, record.per_page, record.has_search, record.has_status_filter) == expected
    assert "needle" not in str(record.__dict__)


@pytest.mark.grant_permissions("customers")
def test_list_is_not_counted_as_a_usage_event(client, auth_headers, claim_secrets):
    """Opening or paging the list on screen must not raise the export count of the metrics page."""
    assert client.get(URL, headers=auth_headers).status_code == 200

    with client.application.app_context():
        assert db.session.query(UsageEvent).filter_by(event_type="export.created").count() == 0


@pytest.mark.grant_permissions("customers")
def test_invalid_list_request_emits_no_event(client, auth_headers, claim_secrets, caplog):
    with caplog.at_level("INFO"):
        response = client.get(f"{URL}&per_page=101", headers=auth_headers)

    assert response.status_code == 400
    assert _events(caplog) == []


@pytest.mark.grant_permissions("customers:read")
def test_list_without_customers_write_emits_no_event(client, auth_headers, claim_secrets, caplog):
    with caplog.at_level("INFO"):
        response = client.get(URL, headers=auth_headers)

    assert response.status_code == 403
    assert _events(caplog) == []


@pytest.mark.grant_permissions("customers")
def test_broken_logger_does_not_change_the_list(client, auth_headers, claim_secrets, caplog):
    expected = client.get(URL, headers=auth_headers)
    with (
        mock.patch.object(export_audit, "_write", side_effect=RuntimeError("broken logger")),
        caplog.at_level("INFO"),
    ):
        response = client.get(URL, headers=auth_headers)

    assert response.status_code == expected.status_code == 200
    assert response.get_json() == expected.get_json()
    assert any(getattr(r, "failed_event", None) == LOG_EVENT_EXPORT_CREATED for r in caplog.records)
