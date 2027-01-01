"""Tests for PUT /api/admin/organizations/<id>/xlsx-import (#48)."""

import pytest

from app import db
from app.core.config.constants import LOG_EVENT_AUDIT_SUPER_ADMIN_ORG_ACTION
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.membership.organization.domain.org_feature_flag import (
    XLSX_IMPORT_FLAG,
    OrgFeatureFlag,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin

ORGS_URL = "/api/admin/organizations"


@pytest.fixture
def super_admin_auth_headers(app):
    with app.app_context():
        admin = SuperAdmin(username="flagroot", email="flagroot@example.com")
        admin.set_password("RootPass123!")
        db.session.add(admin)
        db.session.commit()
        tokens = AuthService.generate_tokens(admin)
        return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture
def org_id(app):
    """A plain organization row: the switch never touches the org's schema."""
    with app.app_context():
        organization = Organization(name="Pilotverein", slug="pilotverein")
        db.session.add(organization)
        db.session.commit()
        return organization.id


def _put(client, headers, org_id, body):
    return client.put(f"{ORGS_URL}/{org_id}/xlsx-import", json=body, headers=headers)


def test_switches_the_override_on_off_and_back_to_the_global_value(
    app, client, super_admin_auth_headers, org_id
):
    for value in (True, False, None):
        response = _put(client, super_admin_auth_headers, org_id, {"enabled": value})

        assert response.status_code == 200
        assert response.get_json() == {"xlsx_import_override": value}
        with app.app_context():
            assert OrgFeatureFlag.overrides(XLSX_IMPORT_FLAG).get(org_id) is value


def test_global_setting_is_untouched(app, client, super_admin_auth_headers, org_id):
    with app.app_context():
        AppSetting.set_bool(XLSX_IMPORT_FLAG, False)

    _put(client, super_admin_auth_headers, org_id, {"enabled": True})

    response = client.get("/api/admin/settings/xlsx-import", headers=super_admin_auth_headers)
    assert response.get_json() == {"xlsx_import_enabled": False}


@pytest.mark.parametrize("body", [{}, {"enabled": "yes"}, {"enabled": 1}])
def test_rejects_a_missing_or_malformed_value(client, super_admin_auth_headers, org_id, body):
    response = _put(client, super_admin_auth_headers, org_id, body)

    assert response.status_code == 400
    assert response.get_json()["error_code"] == "organization.xlsx_import_override_invalid"


def test_unknown_organization_returns_404_and_stores_nothing(app, client, super_admin_auth_headers):
    unknown = "00000000-0000-0000-0000-000000000000"

    response = _put(client, super_admin_auth_headers, unknown, {"enabled": True})

    assert response.status_code == 404
    assert response.get_json()["error_code"] == "organization.not_found"
    with app.app_context():
        assert OrgFeatureFlag.overrides(XLSX_IMPORT_FLAG) == {}


def test_org_admin_gets_403_and_anonymous_401(client, admin_auth_headers, org_id):
    refused = _put(client, admin_auth_headers, org_id, {"enabled": True})

    assert refused.status_code == 403
    assert refused.get_json()["error_code"] == "auth.super_admin_required"
    assert _put(client, {}, org_id, {"enabled": True}).status_code == 401


def test_list_shows_the_override_per_organization(app, client, super_admin_auth_headers, test_organization):
    def listed():
        rows = client.get(ORGS_URL, headers=super_admin_auth_headers).get_json()
        return {row["id"]: row["xlsx_import_override"] for row in rows}

    assert listed()[str(test_organization["id"])] is None

    _put(client, super_admin_auth_headers, test_organization["id"], {"enabled": False})

    assert listed()[str(test_organization["id"])] is False


def test_every_switch_is_audited_with_old_and_new_value(client, super_admin_auth_headers, org_id, caplog):
    """``None`` (follow the global value) is logged too, otherwise a reset would look like no switch."""
    with caplog.at_level("INFO"):
        for value in (True, None):
            _put(client, super_admin_auth_headers, org_id, {"enabled": value})
        _put(client, super_admin_auth_headers, org_id, {"enabled": "yes"})

    records = [r for r in caplog.records if getattr(r, "event", None) == LOG_EVENT_AUDIT_SUPER_ADMIN_ORG_ACTION]
    assert [(r.action, r.organization_id, r.previous_value, r.new_value) for r in records] == [
        ("set_xlsx_import_override", str(org_id), None, True),
        ("set_xlsx_import_override", str(org_id), True, None),
    ]
    assert "Pilotverein" not in str([r.__dict__ for r in records])
