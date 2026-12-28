"""Tests for the minimal Docker Engine API client (via docker-socket-proxy)."""

from unittest.mock import MagicMock, patch

import pytest
import requests

from app.features.system_health.domain import docker_client
from app.features.system_health.domain.docker_client import (
    ContainerNotFoundError,
    DockerUnavailableError,
)

_REQUEST = "app.features.system_health.domain.docker_client.requests.request"


@pytest.fixture
def proxy_configured(app, monkeypatch):
    """Point the client at a fake proxy and a fixed container name."""
    monkeypatch.setitem(app.config, "DOCKER_PROXY_URL", "http://proxy:2375/")
    monkeypatch.setitem(app.config, "CLAMAV_CONTAINER_NAME", "advent-clamav")


def _response(status_code: int, payload: dict | None = None) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = payload or {}
    return resp


def test_not_configured_without_url(app, monkeypatch):
    monkeypatch.setitem(app.config, "DOCKER_PROXY_URL", "")
    with app.app_context():
        assert docker_client.is_configured() is False
        with pytest.raises(DockerUnavailableError):
            docker_client.inspect_clamav()


def test_inspect_returns_json_and_uses_configured_name(app, proxy_configured):
    with (
        app.app_context(),
        patch(
            _REQUEST, return_value=_response(200, {"State": {"Running": True}})
        ) as req,
    ):
        result = docker_client.inspect_clamav()

    assert result == {"State": {"Running": True}}
    assert req.call_args.args[:2] == (
        "GET",
        "http://proxy:2375/containers/advent-clamav/json",
    )


def test_container_name_is_url_quoted(app, proxy_configured, monkeypatch):
    monkeypatch.setitem(app.config, "CLAMAV_CONTAINER_NAME", "../evil name")
    with app.app_context(), patch(_REQUEST, return_value=_response(200, {})) as req:
        docker_client.inspect_clamav()

    assert req.call_args.args[1] == "http://proxy:2375/containers/..%2Fevil%20name/json"


def test_404_raises_container_not_found(app, proxy_configured):
    with (
        app.app_context(),
        patch(_REQUEST, return_value=_response(404)),
        pytest.raises(ContainerNotFoundError),
    ):
        docker_client.inspect_clamav()


def test_connection_error_raises_unavailable(app, proxy_configured):
    with (
        app.app_context(),
        patch(_REQUEST, side_effect=requests.ConnectionError("boom")),
        pytest.raises(DockerUnavailableError),
    ):
        docker_client.inspect_clamav()


def test_proxy_403_raises_unavailable(app, proxy_configured):
    with (
        app.app_context(),
        patch(_REQUEST, return_value=_response(403)),
        pytest.raises(DockerUnavailableError),
    ):
        docker_client.start_clamav()


def test_start_treats_304_as_success(app, proxy_configured):
    """Docker answers 304 when the container is already running — not an error."""
    with app.app_context(), patch(_REQUEST, return_value=_response(304)) as req:
        docker_client.start_clamav()

    assert req.call_args.args[:2] == (
        "POST",
        "http://proxy:2375/containers/advent-clamav/start",
    )


def test_restart_posts_restart_endpoint(app, proxy_configured):
    with app.app_context(), patch(_REQUEST, return_value=_response(204)) as req:
        docker_client.restart_clamav()

    assert req.call_args.args[:2] == (
        "POST",
        "http://proxy:2375/containers/advent-clamav/restart",
    )


@pytest.mark.parametrize("body", [[], None, "text", 42])
def test_non_object_json_body_raises_unavailable(app, proxy_configured, body):
    resp = _response(200)
    resp.json.return_value = body
    with (
        app.app_context(),
        patch(_REQUEST, return_value=resp),
        pytest.raises(DockerUnavailableError),
    ):
        docker_client.inspect_clamav()


def test_malformed_json_body_raises_unavailable(app, proxy_configured):
    resp = _response(200)
    resp.json.side_effect = ValueError("not json")
    with (
        app.app_context(),
        patch(_REQUEST, return_value=resp),
        pytest.raises(DockerUnavailableError),
    ):
        docker_client.inspect_clamav()
