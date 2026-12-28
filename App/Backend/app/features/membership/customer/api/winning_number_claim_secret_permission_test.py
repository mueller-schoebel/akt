"""Claim secrets are only handed out with ``customers:write``.

A ticket's `claim_secret` (and the claim URL / QR code that embed it) lets
whoever holds it claim a still-blank ticket in the CustomerPWA — a
takeover capability, not read access. These tests pin that the ticket
list and QR endpoints need `customers:write`, and that the read-level
customer/winning-number GETs no longer leak the plaintext secret. The
print-shop exports hand out every secret of a year at once and therefore
need `customers:write` on top of `reports`.
"""

import io

import openpyxl
import pytest
from flask import g

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.customer.domain.winning_number_bulk_generation_service import (
    WinningNumberBulkGenerationService,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

YEAR = 2041


@pytest.fixture
def blank_ticket(client, test_organization):
    """Create one blank ticket for YEAR.

    Returns:
        tuple: `(id, claim_secret)` of the created ticket.
    """
    with client.application.app_context(), client.application.test_request_context("/"):
        g.org_session = get_org_session(test_organization["id"])
        (row,) = WinningNumberBulkGenerationService.generate_blank_numbers(
            g.org_session, year=YEAR, count=1
        )
        return row.id, str(row.claim_secret)


@pytest.mark.grant_permissions("customers:read")
class TestReadOnlyUser:
    """A `customers:read` grant must not reveal claim secrets."""

    def test_ticket_list_is_forbidden(self, client, auth_headers, blank_ticket):
        """The ticket list (claim URLs) needs write access."""
        response = client.get(f"/api/customers/winning-numbers?year={YEAR}", headers=auth_headers)

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.write_permission_required"

    def test_qr_code_is_forbidden(self, client, auth_headers, blank_ticket):
        """The QR code (claim URL as image) needs write access."""
        ticket_id, _ = blank_ticket
        response = client.get(
            f"/api/customers/winning-numbers/{ticket_id}/qr", headers=auth_headers
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.write_permission_required"

    def test_winning_numbers_by_year_omit_claim_secret(self, client, auth_headers, blank_ticket):
        """The read-level by-year listing includes blank tickets but not their secrets."""
        _, secret = blank_ticket
        response = client.get(
            f"/api/customers/winning-numbers/year/{YEAR}", headers=auth_headers
        )

        assert response.status_code == 200
        data = response.get_json()
        assert len(data) == 1
        assert "claim_secret" not in data[0]
        assert secret not in response.get_data(as_text=True)


@pytest.mark.grant_permissions("customers:write")
class TestWriteUser:
    """A `customers:write` grant may see claim URLs and QR codes."""

    def test_ticket_list_is_allowed(self, client, auth_headers, blank_ticket):
        """The ticket list returns the claim URL to a write user."""
        _, secret = blank_ticket
        response = client.get(f"/api/customers/winning-numbers?year={YEAR}", headers=auth_headers)

        assert response.status_code == 200
        (ticket,) = response.get_json()["winning_numbers"]
        assert secret in ticket["claim_url"]

    def test_ticket_list_sets_no_store(self, client, auth_headers, blank_ticket):
        """The list carries claim URLs with secrets, so no cache may keep it (AT-372)."""
        response = client.get(f"/api/customers/winning-numbers?year={YEAR}", headers=auth_headers)

        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "private, no-store"

    def test_qr_code_is_allowed(self, client, auth_headers, blank_ticket):
        """The QR code is served to a write user."""
        ticket_id, _ = blank_ticket
        response = client.get(
            f"/api/customers/winning-numbers/{ticket_id}/qr", headers=auth_headers
        )

        assert response.status_code == 200
        assert response.mimetype == "image/png"

    def test_qr_code_sets_no_store(self, client, auth_headers, blank_ticket):
        """The QR image embeds the secret, so no cache may keep it."""
        ticket_id, _ = blank_ticket
        response = client.get(
            f"/api/customers/winning-numbers/{ticket_id}/qr", headers=auth_headers
        )

        assert response.status_code == 200
        assert "no-store" in response.headers["Cache-Control"]


class TestUserWithoutCustomersGrant:
    """A user with no `customers` grant at all gets the generic feature error."""

    def test_ticket_list_is_forbidden(self, client, auth_headers, blank_ticket):
        """No grant at all: feature permission, not write permission, is missing."""
        response = client.get(f"/api/customers/winning-numbers?year={YEAR}", headers=auth_headers)

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.feature_permission_required"

    def test_qr_code_is_forbidden(self, client, auth_headers, blank_ticket):
        """No grant at all: feature permission, not write permission, is missing."""
        ticket_id, _ = blank_ticket
        response = client.get(
            f"/api/customers/winning-numbers/{ticket_id}/qr", headers=auth_headers
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.feature_permission_required"


@pytest.fixture
def super_admin_headers(app):
    """Authorization headers for a platform SuperAdmin (no org membership)."""
    with app.app_context():
        super_admin = SuperAdmin(username="root", email="root@example.com")
        super_admin.set_password("RootPass123!")
        db.session.add(super_admin)
        db.session.commit()
        access_token = AuthService.generate_tokens(super_admin)["access_token"]
    return {"Authorization": f"Bearer {access_token}"}


class TestSuperAdmin:
    """A SuperAdmin token is not an org principal and never sees claim secrets."""

    def test_ticket_list_is_forbidden(self, client, super_admin_headers):
        """The ticket list rejects a SuperAdmin token."""
        response = client.get(
            f"/api/customers/winning-numbers?year={YEAR}", headers=super_admin_headers
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.feature_permission_required"

    def test_qr_code_is_forbidden(self, client, super_admin_headers, blank_ticket):
        """The QR endpoint rejects a SuperAdmin token."""
        ticket_id, _ = blank_ticket
        response = client.get(
            f"/api/customers/winning-numbers/{ticket_id}/qr", headers=super_admin_headers
        )

        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.feature_permission_required"


@pytest.mark.grant_permissions("customers:read")
def test_qr_permission_is_checked_before_pwa_flag(app, client, auth_headers, blank_ticket, test_organization):
    """With the PWA off, a read-only user still gets the permission error, not the PWA one."""
    ticket_id, _ = blank_ticket
    with app.app_context():
        db.session.get(Organization, test_organization["id"]).pwa_enabled = False
        db.session.commit()

    response = client.get(f"/api/customers/winning-numbers/{ticket_id}/qr", headers=auth_headers)

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.write_permission_required"


PRINT_SHOP_ROUTES = (
    f"/api/exports/print-shop/{YEAR}",
    f"/api/exports/print-shop/{YEAR}/qr-zip",
)


@pytest.mark.grant_permissions("reports:read")
@pytest.mark.parametrize("url", PRINT_SHOP_ROUTES)
def test_print_shop_exports_need_customers_write(client, auth_headers, blank_ticket, url):
    """`reports` alone does not unlock the bulk claim-secret / QR exports."""
    response = client.get(url, headers=auth_headers)

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


@pytest.mark.grant_permissions("reports:read", "customers:read")
@pytest.mark.parametrize("url", PRINT_SHOP_ROUTES)
def test_print_shop_exports_reject_customers_read(client, auth_headers, blank_ticket, url):
    """`customers:read` is not enough either — the exports need write access."""
    response = client.get(url, headers=auth_headers)

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.write_permission_required"


@pytest.mark.grant_permissions("customers:write")
@pytest.mark.parametrize("url", PRINT_SHOP_ROUTES)
def test_print_shop_exports_need_reports(client, auth_headers, blank_ticket, url):
    """`customers:write` alone does not unlock the exports either."""
    response = client.get(url, headers=auth_headers)

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


@pytest.mark.grant_permissions("reports:read", "customers:write")
@pytest.mark.parametrize("url", PRINT_SHOP_ROUTES)
def test_print_shop_exports_allowed_with_both_grants(client, auth_headers, blank_ticket, url):
    """`reports:read` plus `customers:write` gets the export, never cached."""
    response = client.get(url, headers=auth_headers)

    assert response.status_code == 200
    assert "no-store" in response.headers["Cache-Control"]


@pytest.mark.parametrize("url", PRINT_SHOP_ROUTES)
def test_print_shop_exports_reject_super_admin(client, super_admin_headers, blank_ticket, url):
    """A SuperAdmin token is no org principal and never gets a year's secrets."""
    response = client.get(url, headers=super_admin_headers)

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


@pytest.mark.parametrize("url", PRINT_SHOP_ROUTES)
def test_print_shop_exports_allowed_for_org_admin(client, admin_auth_headers, blank_ticket, url):
    """An org admin bypasses the feature grants and gets the export, never cached."""
    response = client.get(url, headers=admin_auth_headers)

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "private, no-store"


@pytest.mark.grant_permissions("reports:read")
@pytest.mark.parametrize("url", PRINT_SHOP_ROUTES)
def test_print_shop_permission_is_checked_before_pwa_flag(
    app, client, auth_headers, blank_ticket, test_organization, url
):
    """With the PWA off, a user lacking `customers:write` still gets the permission error."""
    with app.app_context():
        db.session.get(Organization, test_organization["id"]).pwa_enabled = False
        db.session.commit()

    response = client.get(url, headers=auth_headers)

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


@pytest.mark.grant_permissions("reports:read", "customers:write")
@pytest.mark.parametrize("url", PRINT_SHOP_ROUTES)
def test_print_shop_exports_refused_when_pwa_disabled(
    app, client, auth_headers, blank_ticket, test_organization, url
):
    """Positive control: with both grants, a disabled PWA still blocks the export."""
    with app.app_context():
        db.session.get(Organization, test_organization["id"]).pwa_enabled = False
        db.session.commit()

    response = client.get(url, headers=auth_headers)

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "organization.pwa_disabled"


@pytest.mark.grant_permissions("reports:read", "customers:write")
def test_print_shop_sheet_lists_the_ticket_secret(client, auth_headers, blank_ticket):
    """The streamed workbook carries the ticket's number, secret and claim URL."""
    _, secret = blank_ticket
    response = client.get(f"/api/exports/print-shop/{YEAR}", headers=auth_headers)

    assert response.status_code == 200
    ws = openpyxl.load_workbook(io.BytesIO(response.data)).active
    (row,) = list(ws.iter_rows(min_row=2, values_only=True))
    assert row[0] == 1
    assert row[1] == secret
    assert row[2].endswith(f"/claim/{secret}?number=1")
