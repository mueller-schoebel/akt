"""AT-235: ticket/QR endpoints refuse an organization whose PWA is switched off.

Existing tickets and the plain list stay readable; only creating tickets in
bulk and anything that renders or exports a claim-URL QR code is blocked.
"""

import pytest
from flask import g

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import WinningNumber
from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
    WinningNumberBulkGenerationService,
)
from app.features.membership.organization.domain.organization_model import Organization

YEAR = 2041


# Grant the permissions the guarded endpoints sit behind.
pytestmark = pytest.mark.grant_permissions("customers", "reports")


@pytest.fixture
def ticket_id(client, test_organization):
    """Create one blank ticket and return its id."""
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        rows = WinningNumberBulkGenerationService.generate_blank_numbers(
            g.org_session, year=YEAR, count=2
        )
        return rows[0].id


def _set_pwa(app, organization_id, enabled: bool) -> None:
    with app.app_context():
        org = db.session.get(Organization, organization_id)
        org.pwa_enabled = enabled
        db.session.commit()


@pytest.fixture
def pwa_off(app, test_organization):
    """Switch the test organization's PWA flag off."""
    _set_pwa(app, test_organization["id"], False)


def _assert_pwa_disabled(response) -> None:
    assert response.status_code == 403
    assert response.get_json()["error_code"] == "organization.pwa_disabled"


@pytest.mark.usefixtures("pwa_off")
class TestPwaDisabled:
    """Every QR/claim-related endpoint answers 403 organization.pwa_disabled."""

    def test_qr_code_is_blocked(self, client, auth_headers, ticket_id):
        _assert_pwa_disabled(
            client.get(f"/api/customers/winning-numbers/{ticket_id}/qr", headers=auth_headers)
        )

    def test_bulk_generation_is_blocked_and_creates_nothing(
        self, client, auth_headers, test_organization
    ):
        _assert_pwa_disabled(
            client.post(
                "/api/customers/winning-numbers/bulk",
                json={"year": YEAR + 1, "count": 3},
                headers=auth_headers,
            )
        )
        with client.application.app_context(), client.application.test_request_context("/"):
            g.org_session = get_org_session(test_organization["id"])
            assert g.org_session.query(WinningNumber).filter_by(year=YEAR + 1).count() == 0

    def test_print_shop_export_is_blocked(self, client, auth_headers):
        _assert_pwa_disabled(client.get(f"/api/exports/print-shop/{YEAR}", headers=auth_headers))

    def test_qr_zip_is_blocked(self, client, auth_headers):
        _assert_pwa_disabled(
            client.get(f"/api/exports/print-shop/{YEAR}/qr-zip", headers=auth_headers)
        )

    def test_existing_tickets_stay_listable(self, client, auth_headers, ticket_id):
        response = client.get(f"/api/customers/winning-numbers?year={YEAR}", headers=auth_headers)

        assert response.status_code == 200
        assert response.get_json()["total"] == 2

    def test_customer_winning_number_assignment_is_not_blocked(
        self, client, auth_headers, ticket_id
    ):
        """The classic (paper) flow of linking numbers to customers keeps working."""
        customer = client.post(
            "/api/customers", json={"first_name": "A", "last_name": "B"}, headers=auth_headers
        ).get_json()
        response = client.post(
            f"/api/customers/{customer['id']}/winning-numbers",
            json={"year": YEAR, "number": 99},
            headers=auth_headers,
        )
        assert response.status_code == 201


class TestPwaEnabled:
    """With the flag on (the fixture default) the same endpoints work."""

    def test_qr_code_and_bulk_work(self, client, auth_headers, ticket_id):
        qr = client.get(f"/api/customers/winning-numbers/{ticket_id}/qr", headers=auth_headers)
        bulk = client.post(
            "/api/customers/winning-numbers/bulk",
            json={"year": YEAR + 1, "count": 3},
            headers=auth_headers,
        )

        assert qr.status_code == 200
        assert bulk.status_code == 201

    def test_qr_zip_works(self, client, auth_headers, ticket_id):
        response = client.get(f"/api/exports/print-shop/{YEAR}/qr-zip", headers=auth_headers)

        assert response.status_code == 200
