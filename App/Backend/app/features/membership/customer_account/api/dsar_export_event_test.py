"""``export.created`` for the DSAR exports, self-service and super admin (#1084, SD-08)."""

import uuid
from unittest import mock

import pytest

from app import db
from app.core.config.constants import LOG_EVENT_EXPORT_CREATED
from app.core.shared.db.org_engine import get_org_session
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.customer_account.domain.data_subject_access_service import (
    DataSubjectAccessService,
)
from app.features.membership.customer_account.domain.models import (
    CustomerAccountOrgLink,
)
from app.features.membership.organization.domain.usage_event_model import UsageEvent
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin
from app.features.tombola.export.domain import export_audit

SELF_URL = "/api/public/customer-portal/account/export-me"
EMAIL = "dsarevent@example.com"


def _admin_url(account_id):
    return f"/api/admin/customer-accounts/{account_id}/export"


@pytest.fixture
def account(client):
    """A registered customer account; returns ``(id, auth headers)``."""
    response = client.post(
        "/api/public/customer-portal/account/register",
        json={"email": EMAIL, "password": "SecurePass123!"},
    )
    data = response.get_json()
    return data["account"]["id"], {"Authorization": f"Bearer {data['access_token']}"}


@pytest.fixture
def super_admin(app):
    """A super admin; returns ``(id, auth headers)``."""
    with app.app_context():
        admin = SuperAdmin(username="dsarevent", email="dsarevent-root@example.com")
        admin.set_password("RootPass123!")
        db.session.add(admin)
        db.session.commit()
        tokens = AuthService.generate_tokens(admin)
        return admin.id, {"Authorization": f"Bearer {tokens['access_token']}"}


def _events(caplog):
    return [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_EXPORT_CREATED]


def _assert_event(record, export_type, actor_id, principal_type, account_id):
    assert record.export_type == export_type
    assert record.record_count == 1  # the account itself; no linked org, no push subscription
    assert (record.subject_type, record.subject_id) == ("customer_account", str(account_id))
    assert record.actor_id == str(actor_id)
    assert record.principal_type == principal_type
    assert record.organization_id is None
    assert record.subject_organization_ids is None
    assert record.row_count is None
    assert record.client_ip == "127.0.0.1"
    assert EMAIL not in str(record.__dict__)


def test_self_service_export_emits_event(client, account, caplog):
    account_id, headers = account
    with caplog.at_level("INFO"):
        response = client.get(SELF_URL, headers=headers)

    assert response.status_code == 200
    [record] = _events(caplog)
    _assert_event(record, "customer_account_self", account_id, "customer_account", account_id)
    with client.application.app_context():
        assert db.session.query(UsageEvent).filter_by(event_type="export.created").count() == 0


def test_admin_export_emits_event(client, account, super_admin, caplog):
    account_id, _ = account
    admin_id, headers = super_admin
    with caplog.at_level("INFO"):
        response = client.get(_admin_url(account_id), headers=headers)

    assert response.status_code == 200
    [record] = _events(caplog)
    _assert_event(record, "customer_account_admin", admin_id, "super_admin", account_id)


@pytest.mark.parametrize("admin", [False, True])
def test_export_names_the_covered_organizations_by_id(
    client, app, account, super_admin, test_organization, caplog, admin
):
    """Account exports carry no org in the JWT: the event lists the covered org ids instead."""
    account_id, account_headers = account
    with app.app_context():
        session = get_org_session(test_organization["id"])
        customer = Customer(first_name="Erika", last_name="Muster", portal_account_id=account_id)
        session.add(customer)
        session.flush()
        session.add(WinningNumber(customer_id=customer.id, number=7, year=2026))
        session.commit()
        session.close()
        db.session.add(
            CustomerAccountOrgLink(
                customer_account_id=account_id, organization_id=test_organization["id"]
            )
        )
        db.session.commit()
    url, headers = (_admin_url(account_id), super_admin[1]) if admin else (SELF_URL, account_headers)
    with caplog.at_level("INFO"):
        response = client.get(url, headers=headers)

    assert response.status_code == 200
    [record] = _events(caplog)
    assert record.subject_organization_ids == [str(test_organization["id"])]
    assert record.organization_id is None
    assert record.record_count == 3  # account + org customer record + 1 winning number
    dumped = str(record.__dict__)
    for secret in ("Erika", "Muster", test_organization["slug"], EMAIL):
        assert secret not in dumped


def test_broken_count_does_not_change_the_export(client, account, caplog):
    """A payload of unexpected shape breaks only the event, never the response."""
    account_id, headers = account
    payload = {"account": {"id": account_id}, "organizations": None, "push_subscriptions": []}
    with (
        mock.patch.object(
            DataSubjectAccessService,
            "export_account_data_with_org_ids",
            return_value=(payload, []),
        ),
        caplog.at_level("INFO"),
    ):
        response = client.get(SELF_URL, headers=headers)

    assert response.status_code == 200
    assert response.get_json() == payload
    assert _events(caplog) == []
    assert any(getattr(r, "failed_event", None) == LOG_EVENT_EXPORT_CREATED for r in caplog.records)


def test_refused_or_failed_export_emits_no_event(client, admin_auth_headers, super_admin, caplog):
    _, headers = super_admin
    with caplog.at_level("INFO"):
        forbidden = client.get(_admin_url(uuid.uuid4()), headers=admin_auth_headers)
        unknown = client.get(_admin_url(uuid.uuid4()), headers=headers)
        anonymous = client.get(SELF_URL)

    assert (forbidden.status_code, unknown.status_code, anonymous.status_code) == (403, 404, 401)
    assert _events(caplog) == []


@pytest.mark.parametrize("admin", [False, True])
def test_broken_logger_does_not_change_the_export(client, account, super_admin, caplog, admin):
    account_id, account_headers = account
    url, headers = (_admin_url(account_id), super_admin[1]) if admin else (SELF_URL, account_headers)
    expected = client.get(url, headers=headers)
    with (
        mock.patch.object(export_audit, "_write", side_effect=RuntimeError("broken logger")),
        caplog.at_level("INFO"),
    ):
        response = client.get(url, headers=headers)

    assert response.status_code == expected.status_code == 200
    assert response.get_json()["account"] == expected.get_json()["account"]
    assert any(getattr(r, "failed_event", None) == LOG_EVENT_EXPORT_CREATED for r in caplog.records)
