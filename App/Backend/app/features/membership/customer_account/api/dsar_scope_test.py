"""Which organizations the account export covers, and its request limit."""

import pytest

from app import db
from app.core.config.constants import LOG_EVENT_EXPORT_CREATED
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.customer_account.domain.models import (
    CustomerAccountOrgLink,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

ACCOUNT_URL = "/api/public/customer-portal/account"
CONTACT = {
    "first_name": "Erika",
    "last_name": "Muster",
    "street": "Hauptstr. 1",
    "city": "Berlin",
    "postal_code": "10115",
}


@pytest.fixture
def account(client):
    """A registered account; returns ``(id, auth headers)``."""
    data = client.post(
        f"{ACCOUNT_URL}/register",
        json={"email": "scope@example.com", "password": "SecurePass123!"},
    ).get_json()
    return data["account"]["id"], {"Authorization": f"Bearer {data['access_token']}"}


@pytest.fixture(params=["self", "super_admin"])
def request_export(request, app, account):
    """Calls one of the two account export endpoints."""
    account_id, headers = account
    url = f"{ACCOUNT_URL}/export-me"
    if request.param == "super_admin":
        with app.app_context():
            admin = SuperAdmin(username="scoperoot", email="scoperoot@example.com")
            admin.set_password("RootPass123!")
            db.session.add(admin)
            db.session.commit()
            token = AuthService.generate_tokens(admin)["access_token"]
        url = f"/api/admin/customer-accounts/{account_id}/export"
        headers = {"Authorization": f"Bearer {token}"}
    return lambda: app.test_client().get(url, headers=headers)


def test_covers_an_organization_that_only_has_contact_data(
    client, app, account, test_organization, request_export, caplog
):
    """Contact self-service stores a customer without an organization link."""
    saved = client.put(
        f"{ACCOUNT_URL}/contact/{test_organization['slug']}", json=CONTACT, headers=account[1]
    )
    assert saved.status_code == 200
    with app.app_context():
        assert db.session.query(CustomerAccountOrgLink).count() == 0

    with caplog.at_level("INFO"):
        response = request_export()

    assert response.status_code == 200
    [organization] = response.get_json()["organizations"]
    assert organization["organization_slug"] == test_organization["slug"]
    assert organization["customer"]["pending_contact_change"]["street"] == "Hauptstr. 1"
    assert organization["customer"]["winning_numbers"] == []
    [record] = [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_EXPORT_CREATED]
    assert record.record_count == 2  # account + customer
    assert record.subject_organization_ids == [str(test_organization["id"])]


def test_unreadable_organization_fails_the_export(app, test_organization, request_export, caplog):
    """No partial export: a schema that cannot be read may hold the person's data."""
    with app.app_context():
        db.session.add(Organization(name="Ohne Schema", slug="ohne-schema-scope"))
        db.session.commit()

    with caplog.at_level("INFO"):
        response = request_export()

    assert response.status_code == 409
    assert response.get_json()["error_code"] == "customer_account.export_incomplete"
    assert not [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_EXPORT_CREATED]


def test_eleventh_export_in_a_minute_is_refused(test_organization, request_export):
    responses = [request_export() for _ in range(11)]

    assert [r.status_code for r in responses] == [200] * 10 + [429]
    assert responses[-1].get_json()["error_code"] == "auth.rate_limited"
