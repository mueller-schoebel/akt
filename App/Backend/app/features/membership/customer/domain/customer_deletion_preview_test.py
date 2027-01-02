"""The preview names what deleting a customer will do, without changing anything."""

from datetime import UTC, date, datetime

import pytest

from app.core.shared.db.org_engine import get_org_session
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.item_model import Item

DRAWN, OPEN = 2024, 2025
NOW = datetime(2024, 12, 1, tzinfo=UTC).replace(tzinfo=None)


@pytest.fixture
def org_id(app, test_organization):
    """The test organization's id inside an app context."""
    with app.app_context():
        yield test_organization["id"]


def _seed(org_id, years, statuses=(), superseded_statuses=()):
    """A customer holding number 7 in ``years``; 2024 has a draw with these prizes."""
    session = get_org_session(org_id)
    customer = Customer(first_name="Erika", last_name="Muster")
    session.add(customer)
    session.flush()
    for year in years:
        session.add(
            WinningNumber(customer_id=customer.id, number=7, year=year, claim_secret=f"s-{year}")
        )
    donator = Donator(name="Bäckerei")
    session.add(donator)
    session.flush()
    item = Item(name="Preis", quantity=9, donator_id=donator.id, year=DRAWN, unit_price=5)
    old = DrawResult(year=DRAWN, draw_at=NOW, superseded_at=NOW)
    current = DrawResult(year=DRAWN, draw_at=NOW)
    session.add_all([item, old, current])
    session.flush()
    for draw, values in ((old, superseded_statuses), (current, statuses)):
        for status in values:
            session.add(
                DrawAssignment(
                    draw_result_id=draw.id,
                    item_id=item.id,
                    draw_date=date(DRAWN, 12, 3),
                    winning_number=7,
                    status=status,
                )
            )
    session.commit()
    customer_id = customer.id
    session.close()
    return customer_id


def _preview(client, headers, customer_id):
    return client.get(f"/api/customers/{customer_id}/deletion-preview", headers=headers)


def test_undrawn_years_only_means_deleted(client, admin_auth_headers, org_id):
    """Without a drawn-year number the customer is deleted and holds no prizes."""
    customer_id = _seed(org_id, [OPEN])

    response = _preview(client, admin_auth_headers, customer_id)

    assert response.status_code == 200
    assert response.get_json() == {"outcome": "deleted", "open_prizes": 0}


def test_drawn_year_means_anonymized_and_counts_open_prizes(client, admin_auth_headers, org_id):
    """Every prize of the current draw that is not handed out counts as open."""
    customer_id = _seed(
        org_id,
        [DRAWN, OPEN],
        statuses=("offen", "problem", "verteilt"),
        superseded_statuses=("offen",),
    )

    response = _preview(client, admin_auth_headers, customer_id)

    assert response.get_json() == {"outcome": "anonymized", "open_prizes": 2}


def test_preview_changes_nothing(client, admin_auth_headers, org_id):
    """Asking must not delete or anonymize."""
    customer_id = _seed(org_id, [DRAWN], statuses=("offen",))

    _preview(client, admin_auth_headers, customer_id)

    session = get_org_session(org_id)
    try:
        assert session.get(Customer, customer_id).first_name == "Erika"
        assert session.query(WinningNumber).count() == 1
    finally:
        session.close()


def test_unknown_customer(client, admin_auth_headers, org_id):
    """The usual not-found error code."""
    response = _preview(client, admin_auth_headers, 999)

    assert response.status_code == 404
    assert response.get_json()["error_code"] == "customer.not_found"


def test_requires_customer_permission(client, auth_headers, org_id):
    """A user without the customers feature is refused."""
    customer_id = _seed(org_id, [OPEN])

    assert _preview(client, auth_headers, customer_id).status_code == 403
