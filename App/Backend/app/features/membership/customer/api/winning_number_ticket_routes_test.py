"""Tests for the admin ticket list and per-ticket QR code endpoints."""

from datetime import datetime

import pytest
from flask import g

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
    WinningNumberBulkGenerationService,
)

YEAR = 2040


# Grant test_user the 'customers' permission for every test in this module.
pytestmark = pytest.mark.grant_permissions("customers")


@pytest.fixture
def tickets(client, test_organization, auth_headers):
    """Create 12 blank tickets for YEAR and assign ticket 3 to a new customer.

    Returns:
        dict: `{number: (id, claim_secret)}` for every created ticket.
    """
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        rows = WinningNumberBulkGenerationService.generate_blank_numbers(
            g.org_session, year=YEAR, count=12
        )
        created = {row.number: (row.id, str(row.claim_secret)) for row in rows}

    customer = client.post(
        "/api/customers",
        json={"first_name": "Erika", "last_name": "Muster"},
        headers=auth_headers,
    ).get_json()
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        from app.features.membership.customer.domain.models import WinningNumber

        ticket = g.org_session.get(WinningNumber, created[3][0])
        ticket.customer_id = customer["id"]
        g.org_session.commit()

    return created


class TestTicketList:
    """GET /api/customers/winning-numbers."""

    def test_lists_blank_and_assigned_tickets_with_claim_urls(
        self, client, auth_headers, test_organization, tickets
    ):
        """Blank tickets are included, and each carries its claim URL."""
        response = client.get(
            f"/api/customers/winning-numbers?year={YEAR}&per_page=5", headers=auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["total"] == 12
        assert data["total_pages"] == 3
        assert [wn["number"] for wn in data["winning_numbers"]] == [1, 2, 3, 4, 5]

        third = data["winning_numbers"][2]
        assert third["customer_name"] == "Erika Muster"
        assert data["winning_numbers"][0]["customer_name"] is None
        _, secret = tickets[3]
        assert third["claim_url"] == (
            f"http://localhost:5174/kunde/{test_organization['slug']}/claim/{secret}?number=3"
        )

    def test_tickets_carry_their_timestamps_in_utc(
        self, client, auth_headers, test_organization, tickets
    ):
        """The ticket list and the customer show creation and late claim (#85) with an offset."""
        from app.features.membership.customer.domain.models import WinningNumber

        with client.application.app_context():
            session = get_org_session(test_organization["id"])
            ticket = session.get(WinningNumber, tickets[3][0])
            ticket.late_claimed_at = datetime(YEAR, 12, 20, 23, 30)
            ticket.created_at = datetime(YEAR, 11, 30, 23, 15)
            customer_id = ticket.customer_id
            session.commit()
            session.close()

        listed = client.get(
            f"/api/customers/winning-numbers?year={YEAR}", headers=auth_headers
        ).get_json()["winning_numbers"]
        customer = client.get(
            f"/api/customers/{customer_id}?year={YEAR}", headers=auth_headers
        ).get_json()

        expected = f"{YEAR}-12-20T23:30:00+00:00"
        assert listed[2]["late_claimed_at"] == expected
        assert listed[0]["late_claimed_at"] is None
        assert customer["winning_numbers"][0]["late_claimed_at"] == expected
        created = f"{YEAR}-11-30T23:15:00+00:00"
        assert listed[2]["created_at"] == created
        assert customer["winning_numbers"][0]["created_at"] == created

    @pytest.mark.parametrize("origin", ["organizer", "customer", None])
    def test_tickets_carry_the_origin_of_their_customers_data(
        self, client, auth_headers, test_organization, tickets, origin
    ):
        """An unknown origin (existing records) is null, as is a blank ticket's (#176)."""
        from app.features.membership.customer.domain.models import WinningNumber

        with client.application.app_context():
            session = get_org_session(test_organization["id"])
            session.get(WinningNumber, tickets[3][0]).customer.data_origin = origin
            session.commit()
            session.close()

        listed = client.get(
            f"/api/customers/winning-numbers?year={YEAR}", headers=auth_headers
        ).get_json()["winning_numbers"]

        assert listed[2]["customer_data_origin"] == origin
        assert listed[0]["customer_data_origin"] is None

    @pytest.mark.parametrize(
        ("status", "expected_total"), [("assigned", 1), ("unassigned", 11), ("all", 12)]
    )
    def test_filters_by_status(self, client, auth_headers, tickets, status, expected_total):
        """The status filter separates blank from assigned tickets."""
        response = client.get(
            f"/api/customers/winning-numbers?year={YEAR}&status={status}", headers=auth_headers
        )

        assert response.status_code == 200
        assert response.get_json()["total"] == expected_total

    def test_search_matches_a_number_prefix(self, client, auth_headers, tickets):
        """Search '1' finds 1, 10, 11, 12; a non-numeric search finds nothing."""
        response = client.get(
            f"/api/customers/winning-numbers?year={YEAR}&search=1", headers=auth_headers
        )
        assert [wn["number"] for wn in response.get_json()["winning_numbers"]] == [1, 10, 11, 12]

        response = client.get(
            f"/api/customers/winning-numbers?year={YEAR}&search=abc", headers=auth_headers
        )
        assert response.get_json()["total"] == 0

    def test_sorts_descending(self, client, auth_headers, tickets):
        """sort_by=number&sort_order=desc puts the highest number first."""
        response = client.get(
            f"/api/customers/winning-numbers?year={YEAR}&sort_by=number&sort_order=desc",
            headers=auth_headers,
        )
        assert response.get_json()["winning_numbers"][0]["number"] == 12

    @pytest.mark.parametrize(
        ("query", "error_code"),
        [
            ("status=bogus", "winning_number.status_invalid"),
            ("sort_by=claim_secret", "pagination.invalid_sort_by"),
            ("per_page=500", "pagination.invalid_per_page"),
        ],
    )
    def test_rejects_invalid_params(self, client, auth_headers, query, error_code):
        """Invalid query params are rejected with a specific error code."""
        response = client.get(f"/api/customers/winning-numbers?{query}", headers=auth_headers)

        assert response.status_code == 400
        assert response.get_json()["error_code"] == error_code

    def test_requires_authentication(self, client):
        """The list is not public."""
        assert client.get("/api/customers/winning-numbers").status_code == 401


class TestTicketQrCode:
    """GET /api/customers/winning-numbers/<id>/qr."""

    def test_png_download(self, client, auth_headers, tickets):
        """Default format is a PNG attachment named after year and number."""
        ticket_id, _ = tickets[5]
        response = client.get(f"/api/customers/winning-numbers/{ticket_id}/qr", headers=auth_headers)

        assert response.status_code == 200
        assert response.mimetype == "image/png"
        assert response.data.startswith(b"\x89PNG")
        assert "attachment" in response.headers["Content-Disposition"]
        assert f"los_{YEAR}_5.png" in response.headers["Content-Disposition"]
        assert "no-store" in response.headers["Cache-Control"]

    def test_svg_inline_preview(self, client, auth_headers, tickets):
        """format=svg&download=0 serves an inline SVG."""
        ticket_id, _ = tickets[5]
        response = client.get(
            f"/api/customers/winning-numbers/{ticket_id}/qr?format=svg&download=0",
            headers=auth_headers,
        )

        assert response.status_code == 200
        assert response.mimetype == "image/svg+xml"
        assert b"<svg" in response.data
        assert "attachment" not in response.headers.get("Content-Disposition", "")

    def test_rejects_unknown_format(self, client, auth_headers, tickets):
        """Only png and svg are supported."""
        ticket_id, _ = tickets[5]
        response = client.get(
            f"/api/customers/winning-numbers/{ticket_id}/qr?format=gif", headers=auth_headers
        )

        assert response.status_code == 400
        assert response.get_json()["error_code"] == "winning_number.qr_format_invalid"

    def test_unknown_ticket_is_404(self, client, auth_headers):
        """A missing ticket yields winning_number.not_found."""
        response = client.get("/api/customers/winning-numbers/999999/qr", headers=auth_headers)

        assert response.status_code == 404
        assert response.get_json()["error_code"] == "winning_number.not_found"
