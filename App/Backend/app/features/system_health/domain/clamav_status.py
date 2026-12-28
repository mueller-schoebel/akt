"""ClamAV availability status + start/restart actions for the Super Admin panel."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

import clamd
from flask import current_app

from app.core.shared.exceptions import DatabaseError, NotFoundError
from app.features.system_health.domain import docker_client

_CACHE_TTL_SECONDS = 5.0
_PING_TIMEOUT_SECONDS = 2.0
_cache: list[tuple[float, ClamavStatus]] = []


@dataclass(frozen=True)
class ClamavStatus:
    """ClamAV availability: `state` is ok | starting | down | unknown."""

    state: str
    reason: str | None = None

    @property
    def available(self) -> bool:
        """Whether uploads can be scanned right now."""
        return self.state == "ok"

    def to_dict(self) -> dict[str, str | None]:
        """Return the JSON-serializable form."""
        return {"state": self.state, "reason": self.reason}


def _ping() -> bool:
    """Return True iff clamd answers PING; never raises."""
    try:
        client = clamd.ClamdNetworkSocket(
            host=current_app.config["CLAMAV_HOST"],
            port=current_app.config["CLAMAV_PORT"],
            timeout=_PING_TIMEOUT_SECONDS,
        )
        # clamd's ping() returns the daemon's reply ("PONG"), not a bool.
        reply: str = client.ping()
    except (clamd.ClamdError, OSError):
        return False
    return reply == "PONG"


def _diagnose() -> ClamavStatus:
    """Probe clamd, then Docker, and classify why ClamAV is (not) available."""
    if _ping():
        return ClamavStatus("ok")
    if not docker_client.is_configured():
        return ClamavStatus("down", "scanner_unreachable")
    try:
        info = docker_client.inspect_clamav()
    except docker_client.ContainerNotFoundError:
        return ClamavStatus("down", "container_missing")
    except docker_client.DockerUnavailableError:
        return ClamavStatus("unknown", "docker_unavailable")
    state = info.get("State", {})
    if not state.get("Running"):
        return ClamavStatus("down", "container_stopped")
    health = state.get("Health", {}).get("Status")
    if health == "starting":
        return ClamavStatus("starting")
    if health == "unhealthy":
        return ClamavStatus("down", "unhealthy")
    return ClamavStatus("down", "scanner_unreachable")


class ClamavStatusService:
    """Read ClamAV status and trigger container start/restart."""

    @staticmethod
    def get_status(force: bool = False) -> ClamavStatus:
        """Return the (briefly cached) ClamAV status; `force` bypasses the cache."""
        now = time.monotonic()
        entry = _cache[0] if _cache else None
        if not force and entry is not None and now - entry[0] < _CACHE_TTL_SECONDS:
            return entry[1]
        status = _diagnose()
        _cache[:] = [(now, status)]
        return status

    @staticmethod
    def invalidate_cache() -> None:
        """Drop the cached status."""
        _cache.clear()

    @staticmethod
    def _run(action: Callable[[], None]) -> ClamavStatus:
        """Run a Docker action, map its errors, and return the fresh status.

        Raises:
            NotFoundError: If the ClamAV container does not exist.
            DatabaseError: If the Docker proxy is unreachable.
        """
        try:
            action()
        except docker_client.ContainerNotFoundError as e:
            raise NotFoundError(
                "ClamAV container not found",
                error_code="platform.clamav_container_missing",
            ) from e
        except docker_client.DockerUnavailableError as e:
            raise DatabaseError(
                "Docker proxy unavailable",
                error_code="platform.clamav_docker_unavailable",
            ) from e
        ClamavStatusService.invalidate_cache()
        return ClamavStatusService.get_status(force=True)

    @staticmethod
    def start() -> ClamavStatus:
        """Start the container and return the fresh status.

        Raises:
            NotFoundError: If the ClamAV container does not exist.
            DatabaseError: If the Docker proxy is unreachable.
        """
        return ClamavStatusService._run(docker_client.start_clamav)

    @staticmethod
    def restart() -> ClamavStatus:
        """Restart the container and return the fresh status.

        Raises:
            NotFoundError: If the ClamAV container does not exist.
            DatabaseError: If the Docker proxy is unreachable.
        """
        return ClamavStatusService._run(docker_client.restart_clamav)
