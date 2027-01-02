"""Winning numbers above the year's highest number are refused on every entry path.

The draw only uses 1 to ``YearMetadata.highest_ticket_number``. Years without
settings, or with 0 (not set yet), have no limit.
"""

import pytest
from flask import g

from app import limiter
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.exceptions import ValidationError
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer.domain.winning_number_assignment import (
    assign_number,
)
from app.features.membership.customer.domain.winning_number_service import (
    WinningNumberService,
)
from app.features.tombola.year.domain.year_metadata_model import YearMetadata

YEAR = 2040
HIGHEST = 20
YEAR_WITH_ZERO = 2041
YEAR_WITHOUT_SETTINGS = 2042
ABOVE = "winning_number.above_highest"

pytestmark = pytest.mark.grant_permissions("customers", "draws")


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """The portal registration is rate-limited across the whole test session."""
    limiter.storage.reset()
    yield
    limiter.storage.reset()


@pytest.fixture
def session(test_organization):
    """An org session; YEAR has the highest number 20, YEAR_WITH_ZERO has 0."""
    org_session = get_org_session(test_organization["id"])
    org_session.add_all(
        [
            YearMetadata(year=YEAR, highest_ticket_number=HIGHEST),
            YearMetadata(year=YEAR_WITH_ZERO, highest_ticket_number=0),
        ]
    )
    org_session.commit()
    yield org_session
    org_session.close()


@pytest.fixture
def customer_id(session):
    """A customer without winning numbers."""
    customer = Customer(first_name="Erika", last_name="Muster")
    session.add(customer)
    session.commit()
    return customer.id


def _add(client, headers, customer_id, number, year=YEAR):
    return client.post(
        f"/api/customers/{customer_id}/winning-numbers",
        json={"number": number, "year": year},
        headers=headers,
    )


def _numbers(session):
    session.rollback()
    return sorted(n for (n,) in session.query(WinningNumber.number))


def _assert_refused(response, error_code=ABOVE):
    assert response.status_code == 400, response.get_json()
    assert response.get_json()["error_code"] == error_code


def test_adding_a_number_above_the_highest_is_refused(client, auth_headers, session, customer_id):
    """The highest number itself is still valid."""
    _assert_refused(_add(client, auth_headers, customer_id, HIGHEST + 1))
    assert _add(client, auth_headers, customer_id, HIGHEST).status_code == 201
    assert _numbers(session) == [HIGHEST]


@pytest.mark.parametrize("year", [YEAR_WITH_ZERO, YEAR_WITHOUT_SETTINGS])
def test_years_without_a_highest_number_have_no_limit(
    client, auth_headers, session, customer_id, year
):
    """Neither missing settings nor the initial 0 limit the numbers."""
    assert _add(client, auth_headers, customer_id, 99999, year).status_code == 201


def test_creating_a_customer_is_all_or_nothing(client, auth_headers, session):
    """One number above the highest leaves no customer and no assignment behind."""
    response = client.post(
        "/api/customers",
        json={
            "first_name": "Erika",
            "last_name": "Muster",
            "winning_numbers": [{"number": n, "year": YEAR} for n in (3, HIGHEST + 1)],
        },
        headers=auth_headers,
    )

    _assert_refused(response)
    assert session.query(Customer).count() == 0
    assert _numbers(session) == []


def test_bulk_generation_above_the_highest_is_refused(client, auth_headers, session):
    """Blank tickets that cannot win are not created either."""

    def generate(count):
        return client.post(
            "/api/customers/winning-numbers/bulk",
            json={"year": YEAR, "count": count},
            headers=auth_headers,
        )

    _assert_refused(generate(HIGHEST + 1), "winning_number.bulk_above_highest")
    assert _numbers(session) == []
    assert generate(HIGHEST).status_code == 201


def test_claiming_a_ticket_above_the_highest_is_refused(client, session, test_organization):
    """An existing blank ticket above the highest number stays unclaimed."""
    ticket = WinningNumber(customer_id=None, number=999, year=YEAR)
    session.add(ticket)
    session.commit()
    account = client.post(
        "/api/public/customer-portal/account/register",
        json={"email": "buyer@example.com", "password": "SecurePass123!"},
    ).get_json()

    def claim():
        return client.post(
            f"/api/public/customer-portal/account/claim/{test_organization['slug']}",
            json={"claim_secret": str(ticket.claim_secret), "winning_number": 999},
            headers={"Authorization": f"Bearer {account['access_token']}"},
        )

    _assert_refused(claim())
    session.rollback()
    assert session.get(WinningNumber, ticket.id).customer_id is None
    assert session.query(Customer).count() == 0

    # Claimed before the rule existed: scanning it again still works.
    settings = session.query(YearMetadata).filter_by(year=YEAR).one()
    settings.highest_ticket_number = 999
    session.commit()
    assert claim().status_code == 200
    settings.highest_ticket_number = HIGHEST
    session.commit()
    assert claim().status_code == 200


def test_reassigning_a_number_above_the_highest(app, session, customer_id):
    """An existing number above the highest gets no new customer but can be removed."""
    session.add(WinningNumber(customer_id=customer_id, number=999, year=YEAR))
    session.commit()
    with app.app_context(), app.test_request_context("/"):
        g.org_session = session
        with pytest.raises(ValidationError) as exc_info:
            WinningNumberService.reassign_winning_number(999, YEAR, customer_id)
        assert exc_info.value.error_code == ABOVE
        WinningNumberService.reassign_winning_number(999, YEAR, None)
    assert _numbers(session) == []


def test_highest_number_cannot_drop_below_a_number_being_added(
    app, client, auth_headers, session, customer_id, monkeypatch
):
    """Changing the settings waits for an open assignment instead of overtaking it."""
    monkeypatch.setitem(app.config, "DB_LOCK_TIMEOUT_MS", 200)
    with app.app_context():
        assign_number(session, session.get(Customer, customer_id), 15, YEAR)

    def lower_to_ten():
        return client.put(
            f"/api/years/{YEAR}/metadata",
            json={"highest_ticket_number": 10, "max_double_winners": 0, "max_triple_winners": 0},
            headers=auth_headers,
        )

    busy = lower_to_ten()
    assert busy.status_code == 409
    assert busy.get_json()["error_code"] == "year_metadata.busy"

    session.commit()
    assert lower_to_ten().status_code == 400


def test_settings_list_existing_numbers_above_the_highest(
    client, auth_headers, session, customer_id
):
    """Numbers stored before the rule existed are shown with the year settings."""
    url = f"/api/years/{YEAR}/metadata"
    session.add(WinningNumber(customer_id=customer_id, number=HIGHEST, year=YEAR))
    session.commit()
    assert client.get(url, headers=auth_headers).get_json()["numbers_above_highest"] == []

    session.add_all(
        [
            WinningNumber(customer_id=customer_id, number=999, year=YEAR),
            WinningNumber(customer_id=None, number=21, year=YEAR),
            WinningNumber(customer_id=customer_id, number=500, year=YEAR + 1),
        ]
    )
    session.commit()
    assert client.get(url, headers=auth_headers).get_json()["numbers_above_highest"] == [21, 999]
