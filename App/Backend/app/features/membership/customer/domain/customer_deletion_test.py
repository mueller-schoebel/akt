"""Deleting a customer with winning numbers in a drawn year anonymizes it (#985).

Winning numbers of a drawn year are the draw's record: deleting the customer
must not remove them (it would bypass the year lock of #965). Such a
customer is anonymized like the retention run does (#861); customers
without drawn-year numbers are still deleted outright.
"""

from datetime import UTC, date, datetime

import pytest

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.utils.claim_secret_crypto import hash_claim_secret
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.retention_anonymizer import (
    scrub_values,
)
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item

DRAWN, OPEN = 2024, 2025
SECRET = "11111111-2222-3333-4444-555555555555"
OPEN_SECRET = "66666666-7777-8888-9999-000000000000"
NOW = datetime(2024, 12, 1, tzinfo=UTC).replace(tzinfo=None)


@pytest.fixture
def org_id(app, test_organization):
    """The test organization's id inside an app context."""
    with app.app_context():
        yield test_organization["id"]


def _seed(org_id, years, portal_account_id=None):
    """A fully filled customer with one winning number per year; 2024 is drawn."""
    session = get_org_session(org_id)
    customer = Customer(
        first_name="Erika",
        last_name="Muster",
        email="erika@example.org",
        phone="0170 1",
        street="Weg 1",
        postal_code="65183",
        city="Wiesbaden",
        notes="Allergie",
        pending_contact_change={"street": "Neuer Weg 2"},
        portal_account_id=portal_account_id,
    )
    session.add(customer)
    session.flush()
    for year in years:
        secret = SECRET if year == DRAWN else OPEN_SECRET
        session.add(
            WinningNumber(customer_id=customer.id, number=7, year=year, claim_secret=secret)
        )
    donator = Donator(name="Bäckerei")
    session.add(donator)
    session.flush()
    draw = DrawResult(year=DRAWN, draw_at=NOW)
    item = Item(
        name="Preis", quantity=1, donator_id=donator.id, year=DRAWN, unit_price=5
    )
    session.add_all([draw, item])
    session.flush()
    session.add(
        DrawAssignment(
            draw_result_id=draw.id,
            item_id=item.id,
            draw_date=date(DRAWN, 12, 3),
            winning_number=7,
            status="verteilt",
            address_snapshot={"street": "Weg 1"},
            pending_change_request={"street": "Weg 3"},
            notes="Klingel defekt",
        )
    )
    session.commit()
    cid = customer.id
    session.close()
    return cid


def _state(org_id, cid):
    """Customer, its winning numbers and the draw assignment, read fresh."""
    session = get_org_session(org_id)
    try:
        customer = session.get(Customer, cid)
        numbers = session.query(WinningNumber).filter_by(number=7).all()
        assignment = session.query(DrawAssignment).one_or_none()
        if customer is not None:
            session.expunge(customer)
        for row in numbers:
            session.expunge(row)
        if assignment is not None:
            session.expunge(assignment)
        return customer, numbers, assignment
    finally:
        session.close()


def _delete(client, admin_auth_headers, cid):
    return client.delete(f"/api/customers/{cid}", headers=admin_auth_headers)


def test_drawn_year_customer_is_anonymized_not_deleted(client, admin_auth_headers, org_id):
    """The row stays without personal data; the drawn-year number is untouched."""
    cid = _seed(org_id, [DRAWN])

    response = _delete(client, admin_auth_headers, cid)

    assert response.status_code == 204
    customer, numbers, assignment = _state(org_id, cid)
    assert customer is not None
    for column, value in scrub_values(Customer, "customer").items():
        assert getattr(customer, column) == value, column
    assert [(n.number, n.year, n.customer_id) for n in numbers] == [(7, DRAWN, cid)]
    assert numbers[0].claim_secret_lookup_hash != hash_claim_secret(SECRET)
    assert assignment.address_snapshot is None
    assert assignment.pending_change_request is None
    assert assignment.notes is None
    assert assignment.status == "verteilt"


def test_mixed_years_keep_drawn_and_drop_undrawn_numbers(client, admin_auth_headers, org_id):
    """A number of a year without a draw goes, as with a plain delete."""
    cid = _seed(org_id, [DRAWN, OPEN])

    assert _delete(client, admin_auth_headers, cid).status_code == 204

    customer, numbers, _ = _state(org_id, cid)
    assert customer is not None
    assert [(n.year, n.customer_id) for n in numbers] == [(DRAWN, cid)]


def test_customer_without_drawn_year_numbers_is_deleted(client, admin_auth_headers, org_id):
    """Only undrawn years: the customer and its numbers are removed as before."""
    cid = _seed(org_id, [OPEN])

    assert _delete(client, admin_auth_headers, cid).status_code == 204

    customer, numbers, _ = _state(org_id, cid)
    assert customer is None
    assert numbers == []
    assert client.get(f"/api/customers/{cid}", headers=admin_auth_headers).status_code == 404


def test_delete_twice_stays_anonymized(client, admin_auth_headers, org_id):
    """Deleting an already anonymized customer again is harmless."""
    cid = _seed(org_id, [DRAWN])

    assert _delete(client, admin_auth_headers, cid).status_code == 204
    assert _delete(client, admin_auth_headers, cid).status_code == 204

    customer, numbers, _ = _state(org_id, cid)
    assert customer is not None
    assert customer.email is None
    assert [(n.year, n.customer_id) for n in numbers] == [(DRAWN, cid)]


def test_portal_account_is_released(client, admin_auth_headers, org_id):
    """Same portal handling as retention: org link and unused account go."""
    account = CustomerAccount()
    account.email, account.first_name, account.last_name = (
        "erika@example.org",
        "Erika",
        "Muster",
    )
    account.set_password("geheim-12345")
    db.session.add(account)
    db.session.flush()
    account_id = account.id
    db.session.add(
        CustomerAccountOrgLink(customer_account_id=account_id, organization_id=org_id)
    )
    db.session.commit()
    cid = _seed(org_id, [DRAWN], portal_account_id=account_id)

    assert _delete(client, admin_auth_headers, cid).status_code == 204

    customer, _, _ = _state(org_id, cid)
    assert customer.portal_account_id is None
    db.session.expire_all()
    assert CustomerAccountOrgLink.query.filter_by(organization_id=org_id).count() == 0
    assert db.session.get(CustomerAccount, account_id) is None


def test_person_export_of_anonymized_customer(client, admin_auth_headers, org_id):
    """The data export still works and holds no personal data."""
    cid = _seed(org_id, [DRAWN])
    _delete(client, admin_auth_headers, cid)

    response = client.get(
        f"/api/exports/persons/customers/{cid}", headers=admin_auth_headers
    )

    assert response.status_code == 200
    assert "erika@example.org" not in response.get_data(as_text=True)
    assert "Muster" not in response.get_data(as_text=True)
