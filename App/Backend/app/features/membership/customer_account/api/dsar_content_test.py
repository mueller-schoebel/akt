"""The account export holds the same data as the per-person export of the organizer app."""

from datetime import date

import pytest

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.models import (
    CustomerAccount,
    CustomerAccountOrgLink,
)
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.donator.domain.models import Donator
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import mark_superseded
from app.features.tombola.item.domain.item_model import Item

EMAIL = "content@example.com"
SECRETS = ("PUSH-ENDPOINT", "P256DH-KEY", "AUTH-KEY", "CLAIM-SECRET")
CHANGE_REQUEST = {"street": "Neustr. 2", "requested_at": "2026-12-01T00:00:00"}


def _assignment(draw, item, number, day, **extra):
    return DrawAssignment(
        draw_result_id=draw.id,
        item_id=item.id,
        winning_number=number,
        draw_date=day,
        quantity=1,
        **extra,
    )


def _add_draws(session):
    """Ticket 7/2026 wins in a superseded and in the current draw; the rest is other people's."""
    donator = Donator(name="Spender")
    session.add(donator)
    session.flush()
    names = ("Alter Preis", "Brotkorb", "Fremdpreis")
    old_item, item, foreign_item = (
        Item(name=name, unit_price=1, quantity=1, year=2026, donator_id=donator.id)
        for name in names
    )
    old_draw = DrawResult(year=2026)
    session.add_all([old_item, item, foreign_item, old_draw])
    session.flush()
    session.add(_assignment(old_draw, old_item, 7, date(2026, 12, 1), status="offen"))
    session.flush()
    mark_superseded(session, 2026)
    draw, last_year = DrawResult(year=2026), DrawResult(year=2025)
    session.add_all([draw, last_year])
    session.flush()
    session.add_all(
        [
            _assignment(
                draw,
                item,
                7,
                date(2026, 12, 2),
                status="verteilt",
                notes="Klingel defekt",
                delivery_method="Abholung",
                address_snapshot={"street": "Hauptstr. 1", "city": "Berlin"},
                pending_change_request=CHANGE_REQUEST,
            ),
            _assignment(draw, foreign_item, 8, date(2026, 12, 3), status="offen"),
            _assignment(last_year, foreign_item, 7, date(2025, 12, 3), status="offen"),
        ]
    )


@pytest.fixture
def account(client, app, test_organization):
    """A linked account with a won prize; returns ids, auth headers and the password hash."""
    registered = client.post(
        "/api/public/customer-portal/account/register",
        json={"email": EMAIL, "password": "SecurePass123!"},
    ).get_json()
    account_id = registered["account"]["id"]
    with app.app_context():
        session = get_org_session(test_organization["id"])
        customer = Customer(
            first_name="Erika", last_name="Muster", notes="Stammkundin", portal_account_id=account_id
        )
        other = Customer(first_name="Max", last_name="Other")
        session.add_all([customer, other])
        session.flush()
        session.add_all(
            [
                WinningNumber(
                    customer_id=customer.id, number=7, year=2026, claim_secret="CLAIM-SECRET"
                ),
                WinningNumber(customer_id=other.id, number=8, year=2026),
                WinningNumber(customer_id=other.id, number=7, year=2025),
            ]
        )
        _add_draws(session)
        session.commit()
        customer_id = customer.id
        session.close()
        db.session.add_all(
            [
                CustomerAccountOrgLink(
                    customer_account_id=account_id, organization_id=test_organization["id"]
                ),
                PushSubscription(
                    customer_account_id=account_id,
                    endpoint="https://push.example/PUSH-ENDPOINT",
                    p256dh="P256DH-KEY",
                    auth="AUTH-KEY",
                    user_agent="TestAgent/1.0",
                ),
            ]
        )
        db.session.commit()
        password_hash = db.session.query(CustomerAccount).one().password_hash
    return {
        "id": account_id,
        "customer_id": customer_id,
        "headers": {"Authorization": f"Bearer {registered['access_token']}"},
        "password_hash": password_hash,
    }


@pytest.fixture(params=["self", "super_admin"])
def export(request, client, app, account):
    """The response of each of the two account export endpoints."""
    if request.param == "self":
        url = "/api/public/customer-portal/account/export-me"
        headers = account["headers"]
    else:
        with app.app_context():
            admin = SuperAdmin(username="contentroot", email="contentroot@example.com")
            admin.set_password("RootPass123!")
            db.session.add(admin)
            db.session.commit()
            token = AuthService.generate_tokens(admin)["access_token"]
        url = f"/api/admin/customer-accounts/{account['id']}/export"
        headers = {"Authorization": f"Bearer {token}"}
    # The app client keeps the registration cookies; a fresh one sends only the header.
    response = app.test_client().get(url, headers=headers)
    assert response.status_code == 200
    return response


def test_contains_own_draw_assignments_only(export):
    [organization] = export.get_json()["organizations"]
    [current] = organization["customer"]["draw_assignments"]

    assert current["item_name"] == "Brotkorb"
    assert current["status"] == "verteilt"
    assert current["delivery_method"] == "Abholung"
    assert current["address_snapshot"] == {"street": "Hauptstr. 1", "city": "Berlin"}
    assert current["pending_change_request"] == CHANGE_REQUEST
    assert "Fremdpreis" not in export.get_data(as_text=True)


def test_contains_no_prizes_of_superseded_draws(export):
    assert "Alter Preis" not in export.get_data(as_text=True)


def test_contains_no_internal_notes(export):
    """Neither the note on the customer nor the one on the prize is handed out."""
    body = export.get_data(as_text=True)

    for internal in ("Stammkundin", "Klingel defekt", '"notes"'):
        assert internal not in body


def test_contains_the_push_device_description(export):
    [subscription] = export.get_json()["push_subscriptions"]

    assert subscription["user_agent"] == "TestAgent/1.0"
    assert subscription["consent_timestamp"] and subscription["created_at"]


def test_contains_no_credentials(export, account):
    body = export.get_data(as_text=True)

    for secret in (*SECRETS, account["password_hash"]):
        assert secret not in body


def test_matches_the_per_person_export(export, app, account, admin_auth_headers):
    """Both exports describe the same customer with the same fields and values."""
    person = (
        app.test_client()
        .get(
            f"/api/exports/persons/customers/{account['customer_id']}",
            headers=admin_auth_headers,
        )
        .get_json()
    )
    data = export.get_json()
    [organization] = data["organizations"]

    assert organization["customer"] == {
        **person["customer"],
        "winning_numbers": person["winning_numbers"],
        "draw_assignments": person["draw_assignments"],
    }
    assert {**data["account"], "push_subscriptions": data["push_subscriptions"]} == person[
        "portal_account"
    ]


def test_timestamps_carry_the_utc_offset_and_dates_do_not(export):
    data = export.get_json()
    customer = data["organizations"][0]["customer"]
    [subscription] = data["push_subscriptions"]

    for timestamp in (
        data["account"]["created_at"],
        customer["updated_at"],
        customer["winning_numbers"][0]["created_at"],
        subscription["consent_timestamp"],
    ):
        assert timestamp.endswith("+00:00")
    assert [a["draw_date"] for a in customer["draw_assignments"]] == ["2026-12-02"]
