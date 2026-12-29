"""Tests for the origin of customer data (#176): set once, never changed by the other side."""

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.features.customer_portal.domain.contact_self_service import (
    ContactSelfServiceService,
)
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.claim_service import (
    WinningNumberClaimService,
)
from app.features.membership.customer_account.domain.services import (
    CustomerAccountService,
)

YEAR = 2025
CONTACT = {
    "first_name": "Ada",
    "last_name": "Lovelace",
    "street": "Weg 1",
    "city": "Berlin",
    "postal_code": "10115",
}


@pytest.fixture
def account_id(app):
    """A registered customer account."""
    with app.app_context():
        return CustomerAccountService.register(
            email="origin@example.com", password="SecurePass123!"
        ).id


@pytest.fixture
def secrets(app, test_organization):
    """Claim secrets of the blank tickets 1 and 2."""
    with app.app_context():
        session = get_org_session(test_organization["id"])
        tickets = [WinningNumber(number=number, year=YEAR) for number in (1, 2)]
        session.add_all(tickets)
        session.commit()
        result = {ticket.number: ticket.claim_secret for ticket in tickets}
        session.close()
        return result


def _claim(account_id, org, secrets, number):
    WinningNumberClaimService.claim_winning_number(
        account_id, org["slug"], secrets[number], number
    )


def _portal_customer(org, account_id):
    """The id and origin stored for the account's customer."""
    session = get_org_session(org["id"])
    try:
        customer = session.query(Customer).filter_by(portal_account_id=account_id).one()
        return customer.id, customer.data_origin
    finally:
        session.close()


def test_claim_records_the_customer_as_origin(app, test_organization, account_id, secrets):
    with app.app_context():
        _claim(account_id, test_organization, secrets, 1)
        assert _portal_customer(test_organization, account_id)[1] == "customer"


def test_contact_self_service_records_the_customer_as_origin(app, test_organization, account_id):
    with app.app_context():
        ContactSelfServiceService.propose_contact(account_id, test_organization["slug"], **CONTACT)
        assert _portal_customer(test_organization, account_id)[1] == "customer"


def test_organizer_entry_records_the_organizer_and_ignores_a_sent_origin(client, admin_auth_headers):
    created = client.post(
        "/api/customers",
        json={"first_name": "Max", "last_name": "Muster", "data_origin": "customer"},
        headers=admin_auth_headers,
    )
    assert created.status_code == 201
    assert created.get_json()["data_origin"] == "organizer"

    updated = client.put(
        f"/api/customers/{created.get_json()['id']}",
        json={"first_name": "Moritz", "data_origin": "customer"},
        headers=admin_auth_headers,
    )
    assert updated.get_json()["first_name"] == "Moritz"
    assert updated.get_json()["data_origin"] == "organizer"


def test_organizer_changes_keep_the_customer_as_origin(
    client, admin_auth_headers, test_organization, account_id, secrets
):
    """Editing, accepting a contact change, adding a number and a second claim change nothing."""
    with client.application.app_context():
        _claim(account_id, test_organization, secrets, 1)
        ContactSelfServiceService.propose_contact(account_id, test_organization["slug"], **CONTACT)
        customer_id, _ = _portal_customer(test_organization, account_id)

    url = f"/api/customers/{customer_id}"
    accepted = client.post(f"{url}/accept-contact-change", headers=admin_auth_headers)
    assert accepted.get_json()["first_name"] == "Ada"
    edited = client.put(url, json={"first_name": "Grace"}, headers=admin_auth_headers)
    assert edited.get_json()["first_name"] == "Grace"
    added = client.post(
        f"{url}/winning-numbers", json={"number": 9, "year": YEAR}, headers=admin_auth_headers
    )
    assert added.status_code == 201

    with client.application.app_context():
        _claim(account_id, test_organization, secrets, 2)
        assert _portal_customer(test_organization, account_id) == (customer_id, "customer")
