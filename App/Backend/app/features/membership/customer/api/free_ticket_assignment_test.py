"""Assigning free (blank) tickets to customers by hand (#234).

Setting up a year creates its tickets 1..N without a customer, each with the
``claim_secret`` of its printed QR code. Giving such a number to a customer
must take over that row: inserting a second one violates
``uix_winning_number_year``, and a new secret would break the printed code.
"""

import threading
import time

import pytest
from sqlalchemy import select, text

from app import db, limiter
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain import winning_number_service
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.tombola.year.domain.year_metadata_model import YearMetadata

YEAR = 2040
TICKETS = 5
WAIT_SECONDS = 15

pytestmark = pytest.mark.grant_permissions("customers")


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """The portal registration is rate-limited across the whole test session."""
    limiter.storage.reset()
    yield
    limiter.storage.reset()


@pytest.fixture
def org_id(test_organization):
    """Set up YEAR with the free tickets 1..TICKETS, as the year settings do."""
    session = get_org_session(test_organization["id"])
    session.add(YearMetadata(year=YEAR, highest_ticket_number=TICKETS))
    session.add_all(WinningNumber(number=n, year=YEAR) for n in range(1, TICKETS + 1))
    session.commit()
    session.close()
    return test_organization["id"]


def _ticket(org_id, number):
    """``(id, customer_id, claim_secret)`` of the ticket, or None without a row."""
    session = get_org_session(org_id)
    try:
        row = session.execute(
            select(WinningNumber).filter_by(number=number, year=YEAR)
        ).scalar_one_or_none()
        return row and (row.id, row.customer_id, row.claim_secret)
    finally:
        session.close()


def _create_customer(client, headers, *numbers):
    return client.post(
        "/api/customers",
        json={
            "first_name": "Erika",
            "last_name": "Muster",
            "winning_numbers": [{"number": n, "year": YEAR} for n in numbers],
        },
        headers=headers,
    )


def _assign(client, headers, customer_id, number):
    return client.post(
        f"/api/customers/{customer_id}/winning-numbers",
        json={"number": number, "year": YEAR},
        headers=headers,
    )


def _claim(client, org_slug, secret, number):
    account = client.post(
        "/api/public/customer-portal/account/register",
        json={"email": "buyer@example.com", "password": "SecurePass123!"},
    ).get_json()
    return client.post(
        f"/api/public/customer-portal/account/claim/{org_slug}",
        json={"claim_secret": secret, "winning_number": number},
        headers={"Authorization": f"Bearer {account['access_token']}"},
    )


def test_assigning_a_free_ticket_takes_over_its_row(client, auth_headers, org_id):
    """The row and the secret of the printed QR code stay the same."""
    ticket_id, _, secret = _ticket(org_id, 3)
    customer = _create_customer(client, auth_headers).get_json()

    response = _assign(client, auth_headers, customer["id"], 3)

    assert response.status_code == 201, response.get_json()
    assert response.get_json()["id"] == ticket_id
    assert _ticket(org_id, 3) == (ticket_id, customer["id"], secret)


def test_creating_a_customer_with_free_tickets(client, auth_headers, org_id):
    """``POST /customers`` with numbers takes over free tickets as well."""
    before = _ticket(org_id, 2)

    response = _create_customer(client, auth_headers, 2, 4, 77)

    assert response.status_code == 201, response.get_json()
    customer_id = response.get_json()["id"]
    assert _ticket(org_id, 2) == (before[0], customer_id, before[2])
    assert _ticket(org_id, 4)[1] == customer_id
    assert _ticket(org_id, 77)[1] == customer_id


def test_an_assigned_ticket_is_refused(client, auth_headers, org_id):
    """A ticket with a customer never changes hands; nothing is created half-way."""
    owner = _create_customer(client, auth_headers, 3).get_json()
    other = _create_customer(client, auth_headers).get_json()

    added = _assign(client, auth_headers, other["id"], 3)
    created = _create_customer(client, auth_headers, 1, 3)
    twice = _create_customer(client, auth_headers, 5, 5)

    for response in (added, created, twice):
        assert response.status_code == 409
        assert response.get_json()["error_code"] == "winning_number.already_assigned"
    assert _ticket(org_id, 3)[1] == owner["id"]
    assert _ticket(org_id, 1)[1] is None
    assert _ticket(org_id, 5)[1] is None
    session = get_org_session(org_id)
    assert session.query(Customer).count() == 2
    session.close()


def test_assigning_to_a_customer_deleted_meanwhile(client, auth_headers, org_id, monkeypatch):
    """The ticket stays free and the error names the customer, not the number."""
    customer = _create_customer(client, auth_headers).get_json()

    def delete_customer(_year):
        session = get_org_session(org_id)
        session.delete(session.get(Customer, customer["id"]))
        session.commit()
        session.close()

    monkeypatch.setattr(winning_number_service, "raise_if_adding_locked", delete_customer)
    response = _assign(client, auth_headers, customer["id"], 3)

    assert response.status_code == 404
    assert response.get_json()["error_code"] == "customer.not_found"
    assert _ticket(org_id, 3)[1] is None


def test_a_manually_assigned_ticket_cannot_be_claimed(
    client, auth_headers, org_id, test_organization
):
    """The printed code still resolves to the ticket, which now has an owner."""
    _, _, secret = _ticket(org_id, 3)
    owner = _create_customer(client, auth_headers, 3).get_json()

    response = _claim(client, test_organization["slug"], secret, 3)

    assert response.status_code == 409
    assert response.get_json()["error_code"] == "winning_number.already_claimed"
    assert _ticket(org_id, 3)[1] == owner["id"]


def test_removing_a_ticket_keeps_its_printed_code_valid(
    client, auth_headers, org_id, test_organization
):
    """Undoing a wrong assignment frees the ticket, so its buyer can still claim it."""
    ticket_id, _, secret = _ticket(org_id, 3)
    _create_customer(client, auth_headers, 3)

    removed = client.delete(f"/api/customers/winning-numbers/{ticket_id}", headers=auth_headers)

    assert removed.status_code == 204
    assert _ticket(org_id, 3) == (ticket_id, None, secret)
    assert _claim(client, test_organization["slug"], secret, 3).status_code == 200


def test_removing_a_number_outside_the_ticket_range_deletes_it(client, auth_headers, org_id):
    """A mistyped number that was never a ticket of the year must not stay behind."""
    customer = _create_customer(client, auth_headers, 77).get_json()

    removed = client.delete(
        f"/api/customers/winning-numbers/{customer['winning_numbers'][0]['id']}",
        headers=auth_headers,
    )

    assert removed.status_code == 204
    assert _ticket(org_id, 77) is None


def test_removing_from_a_sold_out_year_frees_the_ticket(client, auth_headers, org_id):
    """Without any blank ticket left, the complete range 1..N shows they were generated."""
    _create_customer(client, auth_headers, *range(1, TICKETS + 1))
    ticket_id, _, secret = _ticket(org_id, 3)

    client.delete(f"/api/customers/winning-numbers/{ticket_id}", headers=auth_headers)

    assert _ticket(org_id, 3) == (ticket_id, None, secret)


def test_removing_in_a_year_without_generated_tickets_deletes_the_row(
    client, auth_headers, org_id
):
    """A leftover blank row would block generating the year's tickets later."""
    session = get_org_session(org_id)
    session.query(WinningNumber).delete()
    session.commit()
    session.close()
    _create_customer(client, auth_headers, 2, 3)

    client.delete(
        f"/api/customers/winning-numbers/{_ticket(org_id, 3)[0]}", headers=auth_headers
    )

    assert _ticket(org_id, 3) is None


def test_assignment_waits_for_a_running_claim_and_loses(app, client, auth_headers, org_id):
    """A claim that holds the ticket's row lock first keeps the ticket."""
    customer = _create_customer(client, auth_headers).get_json()
    results = {}

    def assign():
        with app.app_context():
            results["response"] = _assign(app.test_client(), auth_headers, customer["id"], 3)
            db.session.remove()

    claim, watcher = get_org_session(org_id), get_org_session(org_id)
    try:
        claimant = Customer(first_name="Anna", last_name="Portal")
        claim.add(claimant)
        ticket = claim.execute(
            select(WinningNumber).filter_by(number=3, year=YEAR).with_for_update()
        ).scalar_one()
        ticket.customer = claimant
        claim.flush()
        claimant_id = claimant.id
        holder = claim.execute(text("SELECT pg_backend_pid()")).scalar()

        thread = threading.Thread(target=assign, daemon=True)
        thread.start()
        deadline, blocked = time.monotonic() + WAIT_SECONDS, 0
        while not blocked and thread.is_alive() and time.monotonic() < deadline:
            blocked = watcher.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE :holder = ANY(pg_blocking_pids(pid))"
                ),
                {"holder": holder},
            ).scalar()
            watcher.rollback()  # pg_stat_activity is a per-transaction snapshot
            time.sleep(0.02)
        claim.commit()
    finally:
        claim.close()
        watcher.close()
    thread.join(WAIT_SECONDS)

    assert blocked, "the assignment did not wait for the claim's row lock"
    assert results["response"].status_code == 409
    assert results["response"].get_json()["error_code"] == "winning_number.already_assigned"
    assert _ticket(org_id, 3)[1] == claimant_id
