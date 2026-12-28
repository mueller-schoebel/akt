"""Minimal Docker Engine API client for the ClamAV container.

Talks to a `docker-socket-proxy` (never the raw Docker socket) over HTTP.
The container name is read from config only — no caller-supplied name —
so a request can never steer this at a different container.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

import requests
from flask import current_app

_TIMEOUT_SECONDS = 5


class DockerUnavailableError(Exception):
    """The Docker proxy is not configured, unreachable, or refused the call."""


class ContainerNotFoundError(Exception):
    """The configured container does not exist."""


def _base_url() -> str | None:
    url = (current_app.config.get("DOCKER_PROXY_URL") or "").rstrip("/")
    return url or None


def is_configured() -> bool:
    """Return whether a Docker proxy URL is configured."""
    return _base_url() is not None


def _container_path(suffix: str) -> str:
    name = quote(current_app.config["CLAMAV_CONTAINER_NAME"], safe="")
    return f"/containers/{name}/{suffix}"


def _call(method: str, path: str) -> requests.Response:
    base = _base_url()
    if base is None:
        raise DockerUnavailableError("DOCKER_PROXY_URL is not configured")
    try:
        response = requests.request(method, f"{base}{path}", timeout=_TIMEOUT_SECONDS)
    except requests.RequestException as e:
        raise DockerUnavailableError("Docker proxy unreachable") from e
    if response.status_code == 404:
        raise ContainerNotFoundError(path)
    # 304 = "already in the requested state" (e.g. start on a running container).
    if response.status_code >= 400:
        raise DockerUnavailableError(f"Docker proxy returned {response.status_code}")
    return response


def inspect_clamav() -> dict[str, Any]:
    """Return the Docker inspect document of the ClamAV container.

    Returns:
        The parsed JSON body of ``GET /containers/{name}/json``.

    Raises:
        DockerUnavailableError: If the proxy is not configured, unreachable or refuses.
        ContainerNotFoundError: If the configured container does not exist.
    """
    response = _call("GET", _container_path("json"))
    try:
        body: Any = response.json()
    except ValueError as e:
        raise DockerUnavailableError("Docker proxy returned a malformed body") from e
    if not isinstance(body, dict):
        raise DockerUnavailableError("Docker proxy returned a non-object body")
    return body


def start_clamav() -> None:
    """Start the ClamAV container (no-op if already running).

    Raises:
        DockerUnavailableError: If the proxy is not configured, unreachable or refuses.
        ContainerNotFoundError: If the configured container does not exist.
    """
    _call("POST", _container_path("start"))


def restart_clamav() -> None:
    """Restart the ClamAV container.

    Raises:
        DockerUnavailableError: If the proxy is not configured, unreachable or refuses.
        ContainerNotFoundError: If the configured container does not exist.
    """
    _call("POST", _container_path("restart"))
