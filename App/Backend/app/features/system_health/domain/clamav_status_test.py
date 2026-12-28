"""Tests for ClamavStatusService."""

from typing import Any
from unittest.mock import patch

import pytest

from app.core.shared.exceptions import DatabaseError, NotFoundError
from app.features.system_health.domain import clamav_status as module
from app.features.system_health.domain.clamav_status import ClamavStatusService
from app.features.system_health.domain.docker_client import (
    ContainerNotFoundError,
    DockerUnavailableError,
)

_PING = "app.features.system_health.domain.clamav_status._ping"
_DC = "app.features.system_health.domain.clamav_status.docker_client"


@pytest.fixture(autouse=True)
def _clear_cache():
    ClamavStatusService.invalidate_cache()
    yield
    ClamavStatusService.invalidate_cache()


def _inspect(running=True, health=None):
    state: dict[str, Any] = {"Running": running}
    if health:
        state["Health"] = {"Status": health}
    return {"State": state}


def _status(app, *, ping, configured=True, inspect=None, inspect_exc=None):
    with app.app_context(), patch(_PING, return_value=ping), patch(_DC) as dc:
        dc.is_configured.return_value = configured
        dc.ContainerNotFoundError = ContainerNotFoundError
        dc.DockerUnavailableError = DockerUnavailableError
        if inspect_exc:
            dc.inspect_clamav.side_effect = inspect_exc
        else:
            dc.inspect_clamav.return_value = inspect
        return ClamavStatusService.get_status(force=True)


def test_ok_when_ping_succeeds(app):
    status = _status(app, ping=True)
    assert (status.state, status.reason, status.available) == ("ok", None, True)


def test_down_without_docker_when_ping_fails(app):
    status = _status(app, ping=False, configured=False)
    assert (status.state, status.reason) == ("down", "scanner_unreachable")
    assert status.available is False


def test_container_missing(app):
    status = _status(app, ping=False, inspect_exc=ContainerNotFoundError("x"))
    assert (status.state, status.reason) == ("down", "container_missing")


def test_container_stopped(app):
    status = _status(app, ping=False, inspect=_inspect(running=False))
    assert (status.state, status.reason) == ("down", "container_stopped")


def test_health_starting_is_starting_not_error(app):
    status = _status(app, ping=False, inspect=_inspect(health="starting"))
    assert (status.state, status.reason) == ("starting", None)


def test_health_unhealthy(app):
    status = _status(app, ping=False, inspect=_inspect(health="unhealthy"))
    assert (status.state, status.reason) == ("down", "unhealthy")


def test_running_but_ping_fails(app):
    status = _status(app, ping=False, inspect=_inspect(health="healthy"))
    assert (status.state, status.reason) == ("down", "scanner_unreachable")


def test_docker_unavailable_is_unknown(app):
    status = _status(app, ping=False, inspect_exc=DockerUnavailableError("x"))
    assert (status.state, status.reason) == ("unknown", "docker_unavailable")


def test_result_is_cached_until_forced_or_invalidated(app):
    with app.app_context(), patch(_PING, return_value=True) as ping:
        ClamavStatusService.get_status()
        ClamavStatusService.get_status()
        assert ping.call_count == 1
        ClamavStatusService.get_status(force=True)
        assert ping.call_count == 2
        ClamavStatusService.invalidate_cache()
        ClamavStatusService.get_status()
        assert ping.call_count == 3


def test_start_invalidates_cache_and_returns_fresh_status(app):
    with app.app_context(), patch(_PING, return_value=False), patch(_DC) as dc:
        dc.is_configured.return_value = True
        dc.ContainerNotFoundError = ContainerNotFoundError
        dc.DockerUnavailableError = DockerUnavailableError
        dc.inspect_clamav.return_value = _inspect(health="starting")
        result = ClamavStatusService.start()

    dc.start_clamav.assert_called_once_with()
    assert result.state == "starting"


def test_restart_calls_docker_restart(app):
    with app.app_context(), patch(_PING, return_value=False), patch(_DC) as dc:
        dc.is_configured.return_value = True
        dc.ContainerNotFoundError = ContainerNotFoundError
        dc.DockerUnavailableError = DockerUnavailableError
        dc.inspect_clamav.return_value = _inspect(health="starting")
        ClamavStatusService.restart()

    dc.restart_clamav.assert_called_once_with()


def test_start_missing_container_maps_to_not_found(app):
    with app.app_context(), patch(_DC) as dc:
        dc.ContainerNotFoundError = ContainerNotFoundError
        dc.DockerUnavailableError = DockerUnavailableError
        dc.start_clamav.side_effect = ContainerNotFoundError("x")
        with pytest.raises(NotFoundError) as exc:
            ClamavStatusService.start()
    assert exc.value.error_code == "platform.clamav_container_missing"


def test_start_docker_unavailable_maps_to_database_error(app):
    with app.app_context(), patch(_DC) as dc:
        dc.ContainerNotFoundError = ContainerNotFoundError
        dc.DockerUnavailableError = DockerUnavailableError
        dc.start_clamav.side_effect = DockerUnavailableError("x")
        with pytest.raises(DatabaseError) as exc:
            ClamavStatusService.start()
    assert exc.value.error_code == "platform.clamav_docker_unavailable"


def test_ping_swallows_clamd_errors(app):
    import clamd

    with app.app_context(), patch.object(module.clamd, "ClamdNetworkSocket") as sock:
        sock.return_value.ping.side_effect = clamd.ConnectionError("nope")
        assert module._ping() is False
        sock.return_value.ping.side_effect = OSError("nope")
        assert module._ping() is False
        sock.return_value.ping.side_effect = None
        # clamd's real ping() returns the reply string "PONG", never a bool.
        sock.return_value.ping.return_value = "PONG"
        assert module._ping() is True
        sock.return_value.ping.return_value = True
        assert module._ping() is False
