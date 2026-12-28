"""Tests for the system-health routes."""

from unittest.mock import patch

import pytest

from app import db
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin
from app.features.system_health.domain.clamav_status import (
    ClamavStatus,
    ClamavStatusService,
)

_GET = "app.features.system_health.api.routes.ClamavStatusService.get_status"
_START = "app.features.system_health.api.routes.ClamavStatusService.start"
_RESTART = "app.features.system_health.api.routes.ClamavStatusService.restart"


@pytest.fixture(autouse=True)
def _clear_cache():
    ClamavStatusService.invalidate_cache()
    yield
    ClamavStatusService.invalidate_cache()


@pytest.fixture
def super_admin_auth_headers(app):
    """Auth headers for a freshly created SuperAdmin (same pattern as organization routes_test)."""
    with app.app_context():
        super_admin = SuperAdmin(username="healthroot", email="healthroot@example.com")
        super_admin.set_password("RootPass123!")
        db.session.add(super_admin)
        db.session.commit()
        tokens = AuthService.generate_tokens(super_admin)
    return {
        "Authorization": f"Bearer {tokens['access_token']}",
        "Content-Type": "application/json",
    }


@pytest.fixture
def super_admin_id(app, super_admin_auth_headers):
    """Id of the SuperAdmin created by ``super_admin_auth_headers``."""
    with app.app_context():
        return str(SuperAdmin.query.filter_by(username="healthroot").one().id)


class TestCapabilities:
    def test_logo_upload_true_when_ok(self, client, admin_auth_headers):
        with patch(_GET, return_value=ClamavStatus("ok")):
            response = client.get(
                "/api/system/capabilities", headers=admin_auth_headers
            )
        assert response.status_code == 200
        assert response.get_json() == {"logo_upload": True}

    @pytest.mark.parametrize("state", ["starting", "down", "unknown"])
    def test_logo_upload_false_otherwise(self, client, admin_auth_headers, state):
        with patch(_GET, return_value=ClamavStatus(state, "scanner_unreachable")):
            response = client.get(
                "/api/system/capabilities", headers=admin_auth_headers
            )
        assert response.get_json() == {"logo_upload": False}

    def test_requires_authentication(self, client):
        assert client.get("/api/system/capabilities").status_code == 401


class TestClamavStatus:
    def test_super_admin_gets_status(self, client, super_admin_auth_headers):
        with patch(_GET, return_value=ClamavStatus("down", "container_stopped")):
            response = client.get(
                "/api/platform/clamav", headers=super_admin_auth_headers
            )
        assert response.status_code == 200
        assert response.get_json() == {"state": "down", "reason": "container_stopped"}

    def test_org_admin_gets_403(self, client, admin_auth_headers):
        response = client.get("/api/platform/clamav", headers=admin_auth_headers)
        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_unauthenticated_gets_401(self, client):
        assert client.get("/api/platform/clamav").status_code == 401


class TestClamavActions:
    @pytest.mark.parametrize(
        "action,target", [("start", _START), ("restart", _RESTART)]
    )
    def test_super_admin_triggers_action(
        self, client, super_admin_auth_headers, action, target
    ):
        with patch(target, return_value=ClamavStatus("starting")) as svc:
            response = client.post(
                f"/api/platform/clamav/{action}", headers=super_admin_auth_headers
            )
        assert response.status_code == 202
        assert response.get_json() == {"state": "starting", "reason": None}
        svc.assert_called_once_with()

    @pytest.mark.parametrize("action", ["start", "restart"])
    def test_org_admin_gets_403(self, client, admin_auth_headers, action):
        with (
            patch(_START) as start_svc,
            patch(_RESTART) as restart_svc,
        ):
            response = client.post(
                f"/api/platform/clamav/{action}", headers=admin_auth_headers
            )
        assert response.status_code == 403
        start_svc.assert_not_called()
        restart_svc.assert_not_called()

    def test_rate_limited(self, client, super_admin_auth_headers):
        with patch(_START, return_value=ClamavStatus("starting")) as svc:
            codes = [
                client.post(
                    "/api/platform/clamav/start", headers=super_admin_auth_headers
                ).status_code
                for _ in range(6)
            ]
        assert codes[:5] == [202] * 5
        assert codes[5] == 429
        assert svc.call_count == 5

    def test_action_is_logged(
        self, client, super_admin_auth_headers, super_admin_id, caplog
    ):
        with (
            patch(_START, return_value=ClamavStatus("starting")),
            caplog.at_level("INFO"),
        ):
            client.post("/api/platform/clamav/start", headers=super_admin_auth_headers)
        messages = [r.getMessage() for r in caplog.records]
        assert any(
            "clamav start requested" in m
            and m.endswith(f"super admin {super_admin_id}")
            for m in messages
        )

    def test_request_cannot_choose_container(self, client, super_admin_auth_headers):
        """A body/query naming a container is ignored: the service takes no arguments."""
        with patch(_START, return_value=ClamavStatus("starting")) as svc:
            client.post(
                "/api/platform/clamav/start?container=advent-db",
                json={"container": "advent-db"},
                headers=super_admin_auth_headers,
            )
        svc.assert_called_once_with()
