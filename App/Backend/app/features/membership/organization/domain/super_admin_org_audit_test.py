"""``audit.super_admin_org_action`` for organization create, delete and restore (#1069, SD-07)."""

from unittest import mock

import pytest

from app import db
from app.core.config.constants import LOG_EVENT_AUDIT_SUPER_ADMIN_ORG_ACTION
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.organization.domain import super_admin_org_audit
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.organization.domain.organization_service import (
    OrganizationService,
)
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

ORGS_URL = "/api/admin/organizations"
SECRETS = ("Signal Verein e.V.", "signal-verein-test", "signaladmin", "signaladmin@example.com", "auditroot")


@pytest.fixture
def super_admin(app):
    """A super admin; returns ``(id, auth headers)``."""
    with app.app_context():
        admin = SuperAdmin(username="auditroot", email="auditroot@example.com")
        admin.set_password("RootPass123!")
        db.session.add(admin)
        db.session.commit()
        tokens = AuthService.generate_tokens(admin)
        return admin.id, {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture
def audited_org(app, org_cleanup):
    """A real organization (admin + schema), cleaned up afterwards."""
    with app.app_context():
        organization, _ = OrganizationService.create_organization(
            name="Signal Verein e.V.",
            slug="signal-verein-test",
            admin_username="signaladmin",
            admin_email="signaladmin@example.com",
            admin_password="AdminPass123!",
        )
        organization_id = organization.id
    yield organization_id
    org_cleanup(organization_id)


def _audit(caplog):
    return [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_AUDIT_SUPER_ADMIN_ORG_ACTION]


def _assert_ids_only(record, actor_id, organization_id, action):
    assert record.actor_id == str(actor_id)
    assert record.principal_type == "super_admin"
    assert record.organization_id == str(organization_id)
    assert record.action == action
    dumped = str(record.__dict__)
    for secret in SECRETS:
        assert secret not in dumped


def test_create_is_audited_with_new_admin_id(app, client, super_admin, org_cleanup, caplog):
    actor_id, headers = super_admin
    payload = {"name": SECRETS[0], "slug": SECRETS[1], "admin_username": SECRETS[2], "admin_email": SECRETS[3]}
    with caplog.at_level("INFO"):
        response = client.post(ORGS_URL, json=payload, headers=headers)
    body = response.get_json()
    try:
        assert response.status_code == 201
        [record] = _audit(caplog)
        _assert_ids_only(record, actor_id, body["organization"]["id"], "create_organization")
        assert record.target_id == body["admin"]["id"]
        assert body["temp_password"] not in str(record.__dict__)
    finally:
        with app.app_context():
            org = Organization.query.filter_by(slug=SECRETS[1]).first()
        if org is not None:
            org_cleanup(org.id)


def test_delete_and_restore_are_audited(client, super_admin, audited_org, caplog):
    actor_id, headers = super_admin
    with caplog.at_level("INFO"):
        assert client.delete(f"{ORGS_URL}/{audited_org}", headers=headers).status_code == 200
        assert client.post(f"{ORGS_URL}/{audited_org}/restore", headers=headers).status_code == 200

    deleted, restored = _audit(caplog)
    _assert_ids_only(deleted, actor_id, audited_org, "delete_organization")
    _assert_ids_only(restored, actor_id, audited_org, "restore_organization")
    assert deleted.target_id is None


def test_refused_action_logs_no_audit_event(client, super_admin, audited_org, caplog):
    """A failed restore (organization is active) writes no audit event: no new log path on errors."""
    _, headers = super_admin
    with caplog.at_level("INFO"):
        response = client.post(f"{ORGS_URL}/{audited_org}/restore", headers=headers)

    assert response.status_code == 400
    assert _audit(caplog) == []


def test_org_admin_token_is_refused_without_audit(client, admin_auth_headers, audited_org, caplog):
    with caplog.at_level("INFO"):
        response = client.delete(f"{ORGS_URL}/{audited_org}", headers=admin_auth_headers)

    assert response.status_code == 403
    assert _audit(caplog) == []


def test_logging_failure_does_not_change_the_response(client, super_admin, audited_org, caplog):
    """The action is committed before the audit line; a broken logger must not turn it into a 500."""
    _, headers = super_admin
    with (
        mock.patch.object(super_admin_org_audit, "_write", side_effect=RuntimeError("broken logger")),
        caplog.at_level("INFO"),
    ):
        response = client.delete(f"{ORGS_URL}/{audited_org}", headers=headers)

    assert response.status_code == 200
    assert response.get_json()["deleted_at"] is not None
    assert any(
        getattr(r, "failed_event", None) == LOG_EVENT_AUDIT_SUPER_ADMIN_ORG_ACTION for r in caplog.records
    )


def test_pwa_switch_is_audited_with_old_and_new_value(client, super_admin, audited_org, caplog):
    """#1076: both directions and a no-op switch are written, ids and booleans only."""
    actor_id, headers = super_admin
    url = f"{ORGS_URL}/{audited_org}/pwa-enabled"
    with caplog.at_level("INFO"):
        first = client.put(url, json={"enabled": True}, headers=headers)
        second = client.put(url, json={"enabled": True}, headers=headers)
        third = client.put(url, json={"enabled": False}, headers=headers)

    assert [r.status_code for r in (first, second, third)] == [200, 200, 200]
    assert third.get_json() == {"pwa_enabled": False}
    records = _audit(caplog)
    for record in records:
        _assert_ids_only(record, actor_id, audited_org, "set_pwa_enabled")
        assert record.target_id is None
    assert [(r.previous_value, r.new_value) for r in records] == [(False, True), (True, True), (True, False)]


def test_refused_pwa_switch_logs_no_audit_event(client, super_admin, audited_org, caplog):
    _, headers = super_admin
    unknown_url = f"{ORGS_URL}/00000000-0000-0000-0000-000000000000/pwa-enabled"
    with caplog.at_level("INFO"):
        invalid = client.put(f"{ORGS_URL}/{audited_org}/pwa-enabled", json={"enabled": "yes"}, headers=headers)
        unknown = client.put(unknown_url, json={"enabled": True}, headers=headers)

    assert (invalid.status_code, unknown.status_code) == (400, 404)
    assert _audit(caplog) == []


def test_pwa_switch_logging_failure_does_not_change_the_response(client, super_admin, audited_org, caplog):
    _, headers = super_admin
    with (
        mock.patch.object(super_admin_org_audit, "_write", side_effect=RuntimeError("broken logger")),
        caplog.at_level("INFO"),
    ):
        response = client.put(f"{ORGS_URL}/{audited_org}/pwa-enabled", json={"enabled": True}, headers=headers)

    assert response.status_code == 200
    assert response.get_json() == {"pwa_enabled": True}
    assert any(
        getattr(r, "failed_event", None) == LOG_EVENT_AUDIT_SUPER_ADMIN_ORG_ACTION for r in caplog.records
    )
