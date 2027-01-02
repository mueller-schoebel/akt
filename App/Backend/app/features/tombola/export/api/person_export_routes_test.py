"""Tests for the per-person GDPR export endpoints (AT-207, Art. 15/20 DSGVO)."""

import json
import logging
from datetime import date
from unittest import mock

import pytest
from flask import g

from app import db
from app.core.config.constants import LOG_EVENT_EXPORT_CREATED
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.auth.domain.user_permission_model import UserPermission
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.models import CustomerAccount
from app.features.membership.customer_account.domain.push_subscription_model import (
    PushSubscription,
)
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.draw.domain.draw_supersession import mark_superseded
from app.features.tombola.export.domain import export_audit
from app.features.tombola.item.domain.item_model import Item


@pytest.fixture
def seeded(app, test_organization):
    """Create two customers (one with a portal account) and two donors with items/draws."""
    with app.app_context(), app.test_request_context("/"):
        g.org_session = session = get_org_session(test_organization["id"])
        account = CustomerAccount(
            email="portal@example.com",
            password_hash="pbkdf2:HASHVALUE",
            first_name="Erika",
            last_name="Muster",
            notify_on_win=True,
            notify_on_door_open=False,
        )
        db.session.add(account)
        db.session.flush()
        db.session.add(
            PushSubscription(
                customer_account_id=account.id,
                endpoint="https://push.example/SECRET-ENDPOINT",
                p256dh="P256DH-KEY",
                auth="AUTH-SECRET",
                user_agent="TestAgent/1.0",
            )
        )
        db.session.commit()
        customer = Customer(
            first_name="Erika",
            last_name="Muster",
            email="erika@example.com",
            phone="0123",
            street="Hauptstr. 1",
            city="Berlin",
            postal_code="10115",
            notes="Lieblingskundin",
            portal_account_id=account.id,
            pending_contact_change={
                "street": "Neustr. 2",
                "requested_at": "2026-01-01T00:00:00",
            },
        )
        other = Customer(first_name="Max", last_name="Other", email="other@example.com")
        donator = Donator(
            name="Bäckerei Müller",
            email="baecker@example.com",
            street="Brotweg",
            house_number="3",
            logo_path="uploads/secret/path.png",
        )
        other_donator = Donator(name="Anderer Spender")
        session.add_all([customer, other, donator, other_donator])
        session.commit()
        item = Item(
            name="Brotkorb",
            unit_price=12.5,
            quantity=1,
            year=2025,
            donator_id=donator.id,
            notes="Spenderhinweis",
        )
        other_item = Item(
            name="Fremdpreis",
            unit_price=1,
            quantity=1,
            year=2025,
            donator_id=other_donator.id,
        )
        session.add_all([item, other_item])
        session.commit()
        wn = WinningNumber(
            customer_id=customer.id,
            number=111,
            year=2025,
            claim_secret="TOPSECRET-CLAIM",
        )
        other_wn = WinningNumber(customer_id=other.id, number=222, year=2025)
        session.add_all([wn, other_wn])
        dr = DrawResult(year=2025)
        session.add(dr)
        session.commit()
        session.add_all(
            [
                DrawAssignment(
                    draw_result_id=dr.id,
                    item_id=item.id,
                    winning_number=111,
                    draw_date=date(2025, 12, 1),
                    quantity=1,
                    status="offen",
                    notes="Klingel defekt",
                    address_snapshot={"street": "Hauptstr. 1", "city": "Berlin"},
                ),
                DrawAssignment(
                    draw_result_id=dr.id,
                    item_id=other_item.id,
                    winning_number=222,
                    draw_date=date(2025, 12, 2),
                    quantity=1,
                    status="offen",
                ),
            ]
        )
        session.commit()
        return {
            "customer": customer.id,
            "other": other.id,
            "donator": donator.id,
            "other_donator": other_donator.id,
        }


def _grant(app, user_id, feature):
    with app.app_context():
        db.session.add(UserPermission(user_id=user_id, feature=f"{feature}:read"))
        db.session.commit()


def test_customer_export_contains_all_personal_data(client, admin_auth_headers, seeded):
    response = client.get(
        f"/api/exports/persons/customers/{seeded['customer']}",
        headers=admin_auth_headers,
    )
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["export"]["subject_type"] == "customer"
    assert data["export"]["schema_version"] == 3
    assert data["customer"]["email"] == "erika@example.com"
    assert data["customer"]["pending_contact_change"]["street"] == "Neustr. 2"
    assert [w["number"] for w in data["winning_numbers"]] == [111]
    assert [a["item_name"] for a in data["draw_assignments"]] == ["Brotkorb"]
    assert data["draw_assignments"][0]["address_snapshot"]["city"] == "Berlin"
    account = data["portal_account"]
    assert account["email"] == "portal@example.com"
    assert account["notify_on_win"] is True
    assert account["push_subscriptions"] == [
        {
            "user_agent": "TestAgent/1.0",
            "created_at": account["push_subscriptions"][0]["created_at"],
            "consent_timestamp": account["push_subscriptions"][0]["consent_timestamp"],
        }
    ]


def test_customer_export_never_contains_secrets_or_other_people(
    client, admin_auth_headers, seeded
):
    response = client.get(
        f"/api/exports/persons/customers/{seeded['customer']}",
        headers=admin_auth_headers,
    )
    body = response.data.decode()
    for leaked in (
        "TOPSECRET-CLAIM",
        "HASHVALUE",
        "SECRET-ENDPOINT",
        "P256DH-KEY",
        "AUTH-SECRET",
        "other@example.com",
        "Fremdpreis",
    ):
        assert leaked not in body
    for key in ("claim_secret", "password_hash", "endpoint", "p256dh"):
        assert key not in body


def test_customer_export_contains_no_internal_notes(client, admin_auth_headers, seeded):
    body = client.get(
        f"/api/exports/persons/customers/{seeded['customer']}",
        headers=admin_auth_headers,
    ).get_data(as_text=True)
    for internal in ("Lieblingskundin", "Klingel defekt", '"notes"'):
        assert internal not in body


def test_customer_without_portal_account_has_null_portal_account(
    client, admin_auth_headers, seeded
):
    response = client.get(
        f"/api/exports/persons/customers/{seeded['other']}", headers=admin_auth_headers
    )
    assert response.status_code == 200
    assert response.get_json()["portal_account"] is None


def test_donor_export_contains_items_without_other_donors(
    client, admin_auth_headers, seeded
):
    response = client.get(
        f"/api/exports/persons/donors/{seeded['donator']}", headers=admin_auth_headers
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["export"]["subject_type"] == "donor"
    assert data["donor"]["name"] == "Bäckerei Müller"
    assert data["donor"]["has_logo"] is True
    assert "logo_path" not in data["donor"]
    assert [i["name"] for i in data["items"]] == ["Brotkorb"]
    assert data["items"][0]["unit_price"] == "12.50"
    assert "Anderer Spender" not in response.data.decode()
    assert data["single_day_draws"] == []


def test_donor_export_lists_the_draws_with_all_prizes_on_one_day(
    app, client, admin_auth_headers, test_organization, seeded
):
    with app.app_context():
        session = get_org_session(test_organization["id"])
        mine, other = seeded["donator"], seeded["other_donator"]
        session.add_all(
            [
                DrawResult(year=2026, single_day_donator_ids=[mine, other]),
                DrawResult(year=2027, single_day_donator_ids=[other]),
            ]
        )
        session.commit()
        session.close()
    response = client.get(f"/api/exports/persons/donors/{mine}", headers=admin_auth_headers)
    draws = response.get_json()["single_day_draws"]
    assert [d["year"] for d in draws] == [2026]
    assert draws[0]["draw_at"].endswith("+00:00")


def test_download_headers_and_opaque_filename(client, admin_auth_headers, seeded):
    response = client.get(
        f"/api/exports/persons/customers/{seeded['customer']}",
        headers=admin_auth_headers,
    )
    disposition = response.headers["Content-Disposition"]
    assert disposition.startswith("attachment")
    assert f"customer_{seeded['customer']}_export_" in disposition
    assert "Erika" not in disposition and "Muster" not in disposition
    assert response.mimetype == "application/json"
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("kind", ["customers", "donors"])
def test_unknown_person_returns_404_with_error_code(
    client, admin_auth_headers, seeded, kind
):
    response = client.get(
        f"/api/exports/persons/{kind}/999999", headers=admin_auth_headers
    )
    assert response.status_code == 404
    assert response.get_json()["error_code"] == (
        "customer.not_found" if kind == "customers" else "donator.not_found"
    )


def test_person_of_another_org_is_not_exportable(
    client, admin_auth_headers, app, seeded
):
    from app.features.membership.organization.domain.organization_service import (
        OrganizationService,
    )

    with app.app_context(), app.test_request_context("/"):
        org, _ = OrganizationService.create_organization(
            name="Other e.V.",
            slug="other-export-org",
            admin_username="otherexp",
            admin_email="otherexp@example.com",
            admin_password="OtherPass123!",
        )
        g.org_session = session = get_org_session(org.id)
        foreign = Customer(first_name="Fremd", last_name="Person")
        session.add(foreign)
        session.commit()
        foreign_id = foreign.id
    missing = max(seeded.values()) + 1000
    assert foreign_id != missing
    response = client.get(
        f"/api/exports/persons/customers/{missing}", headers=admin_auth_headers
    )
    assert response.status_code == 404


def test_requires_authentication(client, seeded):
    assert (
        client.get(f"/api/exports/persons/customers/{seeded['customer']}").status_code
        == 401
    )
    assert (
        client.get(f"/api/exports/persons/donors/{seeded['donator']}").status_code
        == 401
    )


def test_customer_export_requires_customers_feature(
    client, app, test_user, auth_headers, seeded
):
    _grant(app, test_user["id"], "donors")
    response = client.get(
        f"/api/exports/persons/customers/{seeded['customer']}", headers=auth_headers
    )
    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


def test_donor_export_requires_donors_feature(
    client, app, test_user, auth_headers, seeded
):
    _grant(app, test_user["id"], "customers")
    response = client.get(
        f"/api/exports/persons/donors/{seeded['donator']}", headers=auth_headers
    )
    assert response.status_code == 403
    assert response.get_json()["error_code"] == "auth.feature_permission_required"


def test_granted_user_may_export(client, app, test_user, auth_headers, seeded):
    _grant(app, test_user["id"], "customers")
    response = client.get(
        f"/api/exports/persons/customers/{seeded['customer']}", headers=auth_headers
    )
    assert response.status_code == 200


def _export_events(caplog):
    return [
        r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_EXPORT_CREATED
    ]


@pytest.mark.parametrize(
    ("kind", "key", "subject_type", "record_count"),
    [
        # person + 1 winning number + 1 draw + portal account + 1 push subscription
        ("customers", "customer", "customer", 5),
        ("donors", "donator", "donor", 2),  # person + 1 item
    ],
)
def test_export_logs_export_created_with_ids_only(
    client, admin_auth_headers, admin_user, test_organization, seeded, caplog,
    kind, key, subject_type, record_count,
):
    """#1084: the former ``person_data_export`` line is the unified ``export.created`` event."""
    with caplog.at_level(logging.INFO):
        response = client.get(
            f"/api/exports/persons/{kind}/{seeded[key]}", headers=admin_auth_headers
        )
    assert response.status_code == 200
    [record] = _export_events(caplog)
    assert record.export_type == "person"
    assert record.subject_type == subject_type
    assert record.subject_id == str(seeded[key])
    assert (record.record_count, record.row_count) == (record_count, None)
    assert record.actor_id == str(admin_user["id"])
    assert record.principal_type == "user"
    assert record.organization_id == str(test_organization["id"])
    assert record.client_ip == "127.0.0.1"
    dumped = str(record.__dict__).lower()
    for pii in ("erika", "muster", "bäckerei", "example.com", "topsecret", "_export_"):
        assert pii not in dumped


def test_failed_or_forbidden_export_logs_no_event(
    client, app, test_user, auth_headers, admin_auth_headers, seeded, caplog
):
    _grant(app, test_user["id"], "donors")
    with caplog.at_level(logging.INFO):
        missing = client.get("/api/exports/persons/donors/999999", headers=admin_auth_headers)
        forbidden = client.get(
            f"/api/exports/persons/customers/{seeded['customer']}", headers=auth_headers
        )
    assert (missing.status_code, forbidden.status_code) == (404, 403)
    assert _export_events(caplog) == []


def test_broken_logger_does_not_change_the_export(client, admin_auth_headers, seeded, caplog):
    url = f"/api/exports/persons/customers/{seeded['customer']}"
    expected = client.get(url, headers=admin_auth_headers)
    with (
        mock.patch.object(export_audit, "_write", side_effect=RuntimeError("broken logger")),
        caplog.at_level(logging.INFO),
    ):
        response = client.get(url, headers=admin_auth_headers)
    assert response.status_code == expected.status_code == 200
    assert response.headers["Content-Disposition"] == expected.headers["Content-Disposition"]
    assert response.get_json()["customer"] == expected.get_json()["customer"]
    assert any(
        getattr(r, "failed_event", None) == LOG_EVENT_EXPORT_CREATED for r in caplog.records
    )


def test_export_is_rate_limited(client, admin_auth_headers, seeded):
    url = f"/api/exports/persons/customers/{seeded['customer']}"
    codes = [client.get(url, headers=admin_auth_headers).status_code for _ in range(12)]
    assert codes[:10] == [200] * 10
    assert 429 in codes[10:]


def test_customer_export_omits_assignments_of_superseded_draws(
    app, client, admin_auth_headers, seeded, test_organization
):
    """A prize of a repeated draw is no longer valid and is not handed out."""
    url = f"/api/exports/persons/customers/{seeded['customer']}"
    before = client.get(url, headers=admin_auth_headers).get_json()
    with app.app_context():
        session = get_org_session(test_organization["id"])
        mark_superseded(session, 2025)
        session.commit()
        session.close()
    after = client.get(url, headers=admin_auth_headers).get_json()

    assert [a["item_name"] for a in before["draw_assignments"]] == ["Brotkorb"]
    assert after["draw_assignments"] == []
    assert after["winning_numbers"] == before["winning_numbers"]
