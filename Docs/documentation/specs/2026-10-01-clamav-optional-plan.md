# ClamAV optional — Implementation Plan

<!-- MAX_LINES_IGNORE: generated implementation plan (task-by-task), kept as one file for traceability -->

> **Stand der Umsetzung:** Abweichungen vom Plan: Proxy ist `wollomatic/socket-proxy` statt `docker-socket-proxy` (Tecnativa); Task 5 legt die Konstanten in `shared/constants/systemHealth.ts` an statt in `api.ts` (200-Zeilen-Limit); Upload bei Scanner-Ausfall liefert HTTP 500 + `error_code`; Audit ist `logger.info`; Konfiguration über `DOCKER_PROXY_URL`. Details: Abschnitt „Abweichungen“ im Spec.
>
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Das Backend startet unabhängig von ClamAV; der Logo-Upload ist bei nicht verfügbarem Scanner deaktiviert; Superadmins sehen Status + Ursache und können den Container starten/neu starten.

**Architecture:** Neues Backend-Feature `system_health` (Docker-Engine-Client über `requests` gegen einen `docker-socket-proxy`, `ClamavStatusService` mit PING + Container-Inspect, zwei Namespaces). Frontend: Capabilities-Hook für `DonatorLogoControl`, `ClamavStatusPanel` im `SuperAdminScreen`.

**Tech Stack:** Flask-RESTX, `clamd`, `requests` (bereits Abhängigkeiten), Docker Compose, React 19 + antd 5, Vitest + MSW, Pytest.

**Spec:** `Docs/documentation/specs/2026-10-01-clamav-optional-design.md`

## Global Constraints

- Backend-Tests: `<Name>_test.py` direkt neben dem Modul; jedes Package hat `__init__.py` (BE-1, BE-3).
- Max. 200 Zeilen pro Datei (`scripts/check_file_lengths.py`).
- Jede neue `error_code` bekommt `errors.<domain>.<reason>` in `shared.de.json` **und** `shared.en.json`; Frontend nutzt nie `error.message`, sondern `translateApiError` (AGENTS.md §5).
- Neue UI-Komponenten: eigener Ordner + `index.ts` (AGENTS.md §6); Strings in beiden Locale-Dateien.
- Commit-Scope = betroffene Komponente (`feat(system-health)`, `feat(donator)`, `chore(deploy)`), nie die Ticketnummer; Co-Author-/Session-Trailer laut Session-Vorgabe.
- Upload bleibt **fail-closed**: nie ungescannt speichern. Das ist in `logo_service_test.py` bereits für Unreachable/Error/leere Antwort gepinnt (`donator.logo_scan_unavailable`) und wird nicht verändert.
- Containername kommt ausschließlich aus Config (`CLAMAV_CONTAINER_NAME`), nie aus dem Request.

## Abweichungen von der Spec (bewusst)

- **Upload-Fehlerstatus bleibt 500** (bestehendes `DatabaseError`-Mapping) statt 503; die Übersetzung läuft über den unveränderten `error_code`. Ein neuer Exception-Typ wäre Scope-Creep.
- **Audit-Log = strukturierter Logger-Eintrag** (`logger.info`), da im Repo keine Audit-Log-Infrastruktur existiert.
- **`DOCKER_PROXY_URL`** (HTTP) statt `DOCKER_HOST`, weil `requests` statt Docker-SDK genutzt wird (keine neue Abhängigkeit).

## Review Focus

- Backend startet mit `docker compose up`, obwohl ClamAV nie healthy wird (`required: false`).
- Superadmin klickt „Starten“, während der Container schon läuft: Docker antwortet 304 → muss als Erfolg gelten, kein Fehler.
- Proxy/Docker nicht erreichbar (z. B. `make dev-backend`): Status degradiert auf PING, kein 500 beim Status-Abruf.
- Signatur-Ladephase (Container läuft, Health `starting`) wird als `starting` angezeigt, nicht als Fehler.
- Capabilities-Abruf scheitert im Frontend: Upload bleibt bedienbar (Backend ist maßgeblich), kein Crash.
- Doppelklick auf Start/Restart: Rate-Limit greift (429), UI zeigt übersetzten Fehler.

---

### Task 1: Docker-Client + Config

**Files:**

- Create: `App/Backend/app/features/system_health/__init__.py` (leer)
- Create: `App/Backend/app/features/system_health/domain/__init__.py` (leer)
- Create: `App/Backend/app/features/system_health/domain/docker_client.py`
- Create: `App/Backend/app/features/system_health/domain/docker_client_test.py`
- Modify: `App/Backend/app/core/config/config.py` (nach `CLAMAV_PORT`, Zeile ~34)
- Modify: `App/Backend/.env.example` (CLAMAV-Block, Zeile ~160)

**Interfaces:**

- Produces:
  - `class DockerUnavailableError(Exception)`, `class ContainerNotFoundError(Exception)`
  - `is_configured() -> bool`
  - `inspect_clamav() -> dict[str, Any]` (Docker-`/containers/{name}/json`)
  - `start_clamav() -> None`, `restart_clamav() -> None`

- [ ] **Step 1: Failing tests schreiben** — `docker_client_test.py`:

```python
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
    with app.app_context(), patch(_REQUEST, return_value=_response(200, {"State": {"Running": True}})) as req:
        result = docker_client.inspect_clamav()

    assert result == {"State": {"Running": True}}
    assert req.call_args.args[:2] == ("GET", "http://proxy:2375/containers/advent-clamav/json")


def test_container_name_is_url_quoted(app, proxy_configured, monkeypatch):
    monkeypatch.setitem(app.config, "CLAMAV_CONTAINER_NAME", "../evil name")
    with app.app_context(), patch(_REQUEST, return_value=_response(200, {})) as req:
        docker_client.inspect_clamav()

    assert req.call_args.args[1] == "http://proxy:2375/containers/..%2Fevil%20name/json"


def test_404_raises_container_not_found(app, proxy_configured):
    with app.app_context(), patch(_REQUEST, return_value=_response(404)):
        with pytest.raises(ContainerNotFoundError):
            docker_client.inspect_clamav()


def test_connection_error_raises_unavailable(app, proxy_configured):
    with app.app_context(), patch(_REQUEST, side_effect=requests.ConnectionError("boom")):
        with pytest.raises(DockerUnavailableError):
            docker_client.inspect_clamav()


def test_proxy_403_raises_unavailable(app, proxy_configured):
    with app.app_context(), patch(_REQUEST, return_value=_response(403)):
        with pytest.raises(DockerUnavailableError):
            docker_client.start_clamav()


def test_start_treats_304_as_success(app, proxy_configured):
    """Docker answers 304 when the container is already running — not an error."""
    with app.app_context(), patch(_REQUEST, return_value=_response(304)) as req:
        docker_client.start_clamav()

    assert req.call_args.args[:2] == ("POST", "http://proxy:2375/containers/advent-clamav/start")


def test_restart_posts_restart_endpoint(app, proxy_configured):
    with app.app_context(), patch(_REQUEST, return_value=_response(204)) as req:
        docker_client.restart_clamav()

    assert req.call_args.args[:2] == ("POST", "http://proxy:2375/containers/advent-clamav/restart")
```

- [ ] **Step 2: Test laufen lassen** — Run (aus `App/Backend`): `python -m pytest app/features/system_health/domain/docker_client_test.py -v` → Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Config ergänzen** — in `config.py` nach `CLAMAV_PORT`:

```python
    # Docker Engine API reached through the `docker-proxy` compose service
    # (a docker-socket-proxy that only allows container start/restart/inspect),
    # used by the Super Admin "start ClamAV" action. Empty (the default for
    # `make dev-backend`) disables container control; status then degrades to a
    # plain clamd PING.
    DOCKER_PROXY_URL = os.getenv("DOCKER_PROXY_URL", "")
    CLAMAV_CONTAINER_NAME = os.getenv("CLAMAV_CONTAINER_NAME", "advent-clamav")
```

In `.env.example` nach `CLAMAV_PORT=3310`:

```
# Optional: lets the Super Admin start/restart the ClamAV container from the
# app via the docker-socket-proxy compose service. Leave empty for host dev.
DOCKER_PROXY_URL=
CLAMAV_CONTAINER_NAME=advent-clamav
```

- [ ] **Step 4: `docker_client.py` implementieren**

```python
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
    """Return the Docker inspect document of the ClamAV container."""
    return _call("GET", _container_path("json")).json()


def start_clamav() -> None:
    """Start the ClamAV container (no-op if already running)."""
    _call("POST", _container_path("start"))


def restart_clamav() -> None:
    """Restart the ClamAV container."""
    _call("POST", _container_path("restart"))
```

- [ ] **Step 5: Tests grün** — `python -m pytest app/features/system_health/domain/docker_client_test.py -v` → PASS.

- [ ] **Step 6: Commit**

```bash
git add App/Backend/app/features/system_health App/Backend/app/core/config/config.py App/Backend/.env.example
git commit -m "feat(system-health): add Docker proxy client for the ClamAV container"
```

---

### Task 2: ClamavStatusService

**Files:**

- Create: `App/Backend/app/features/system_health/domain/clamav_status.py`
- Create: `App/Backend/app/features/system_health/domain/clamav_status_test.py`

**Interfaces:**

- Consumes: `docker_client.{is_configured, inspect_clamav, start_clamav, restart_clamav, ContainerNotFoundError, DockerUnavailableError}` (Task 1)
- Produces:
  - `@dataclass(frozen=True) class ClamavStatus: state: str; reason: str | None` mit Property `available -> bool` und `to_dict() -> dict[str, str | None]`
  - `ClamavStatusService.get_status(force: bool = False) -> ClamavStatus`
  - `ClamavStatusService.invalidate_cache() -> None`
  - `ClamavStatusService.start() -> ClamavStatus`, `ClamavStatusService.restart() -> ClamavStatus` (werfen `NotFoundError` `platform.clamav_container_missing` / `DatabaseError` `platform.clamav_docker_unavailable`)

- [ ] **Step 1: Failing tests** — `clamav_status_test.py`:

```python
"""Tests for ClamavStatusService."""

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
    state = {"Running": running}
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
        sock.return_value.ping.return_value = True
        assert module._ping() is True
```

- [ ] **Step 2:** Run `python -m pytest app/features/system_health/domain/clamav_status_test.py -v` → FAIL.

- [ ] **Step 3: `clamav_status.py` implementieren**

```python
"""ClamAV availability status + start/restart actions for the Super Admin panel."""

from __future__ import annotations

import time
from dataclasses import dataclass

import clamd
from flask import current_app

from app.core.shared.exceptions import DatabaseError, NotFoundError
from app.features.system_health.domain import docker_client

_CACHE_TTL_SECONDS = 5.0
_PING_TIMEOUT_SECONDS = 2.0
_cache: tuple[float, "ClamavStatus"] | None = None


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
        return client.ping() is True
    except (clamd.ClamdError, OSError):
        return False


def _diagnose() -> ClamavStatus:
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
        global _cache
        now = time.monotonic()
        if not force and _cache is not None and now - _cache[0] < _CACHE_TTL_SECONDS:
            return _cache[1]
        status = _diagnose()
        _cache = (now, status)
        return status

    @staticmethod
    def invalidate_cache() -> None:
        """Drop the cached status."""
        global _cache
        _cache = None

    @staticmethod
    def _run(action) -> ClamavStatus:
        try:
            action()
        except docker_client.ContainerNotFoundError as e:
            raise NotFoundError(
                "ClamAV container not found", error_code="platform.clamav_container_missing"
            ) from e
        except docker_client.DockerUnavailableError as e:
            raise DatabaseError(
                "Docker proxy unavailable", error_code="platform.clamav_docker_unavailable"
            ) from e
        ClamavStatusService.invalidate_cache()
        return ClamavStatusService.get_status(force=True)

    @staticmethod
    def start() -> ClamavStatus:
        """Start the container and return the fresh status."""
        return ClamavStatusService._run(docker_client.start_clamav)

    @staticmethod
    def restart() -> ClamavStatus:
        """Restart the container and return the fresh status."""
        return ClamavStatusService._run(docker_client.restart_clamav)
```

Hinweis: `_run(docker_client.start_clamav)` wird in den Tests über das gepatchte Modul `docker_client` aufgelöst, weil `start()` das Attribut zur Aufrufzeit liest.

- [ ] **Step 4:** Tests grün → PASS.
- [ ] **Step 5: Commit** — `git add App/Backend/app/features/system_health && git commit -m "feat(system-health): add ClamavStatusService"`

---

### Task 3: API-Routen + Registrierung

**Files:**

- Create: `App/Backend/app/features/system_health/api/__init__.py` (leer)
- Create: `App/Backend/app/features/system_health/api/routes.py`
- Create: `App/Backend/app/features/system_health/api/routes_test.py`
- Modify: `App/Backend/app/core/config/app_factory_helpers.py` (Imports ~Zeile 130, Registrierung nach `demo_ns` Zeile 162)

**Interfaces:**

- Consumes: `ClamavStatusService` (Task 2)
- Produces: `GET /api/system/capabilities` → `{"logo_upload": bool}`; `GET /api/platform/clamav` → `{"state","reason"}`; `POST /api/platform/clamav/start|restart` → 202 `{"state","reason"}`

- [ ] **Step 1: Failing tests** — `routes_test.py`:

```python
"""Tests for the system-health routes."""

from unittest.mock import patch

import pytest

from app import db
from app.features.membership.auth.domain.auth_service import AuthService
from app.features.membership.super_admin.domain.super_admin_model import SuperAdmin
from app.features.system_health.domain.clamav_status import ClamavStatus, ClamavStatusService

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
    return {"Authorization": f"Bearer {tokens['access_token']}", "Content-Type": "application/json"}


class TestCapabilities:
    def test_logo_upload_true_when_ok(self, client, admin_auth_headers):
        with patch(_GET, return_value=ClamavStatus("ok")):
            response = client.get("/api/system/capabilities", headers=admin_auth_headers)
        assert response.status_code == 200
        assert response.get_json() == {"logo_upload": True}

    @pytest.mark.parametrize("state", ["starting", "down", "unknown"])
    def test_logo_upload_false_otherwise(self, client, admin_auth_headers, state):
        with patch(_GET, return_value=ClamavStatus(state, "scanner_unreachable")):
            response = client.get("/api/system/capabilities", headers=admin_auth_headers)
        assert response.get_json() == {"logo_upload": False}

    def test_requires_authentication(self, client):
        assert client.get("/api/system/capabilities").status_code == 401


class TestClamavStatus:
    def test_super_admin_gets_status(self, client, super_admin_auth_headers):
        with patch(_GET, return_value=ClamavStatus("down", "container_stopped")):
            response = client.get("/api/platform/clamav", headers=super_admin_auth_headers)
        assert response.status_code == 200
        assert response.get_json() == {"state": "down", "reason": "container_stopped"}

    def test_org_admin_gets_403(self, client, admin_auth_headers):
        response = client.get("/api/platform/clamav", headers=admin_auth_headers)
        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"

    def test_unauthenticated_gets_401(self, client):
        assert client.get("/api/platform/clamav").status_code == 401


class TestClamavActions:
    @pytest.mark.parametrize("action,target", [("start", _START), ("restart", _RESTART)])
    def test_super_admin_triggers_action(self, client, super_admin_auth_headers, action, target):
        with patch(target, return_value=ClamavStatus("starting")) as svc:
            response = client.post(f"/api/platform/clamav/{action}", headers=super_admin_auth_headers)
        assert response.status_code == 202
        assert response.get_json() == {"state": "starting", "reason": None}
        svc.assert_called_once_with()

    @pytest.mark.parametrize("action", ["start", "restart"])
    def test_org_admin_gets_403(self, client, admin_auth_headers, action):
        response = client.post(f"/api/platform/clamav/{action}", headers=admin_auth_headers)
        assert response.status_code == 403

    def test_rate_limited(self, client, super_admin_auth_headers):
        with patch(_START, return_value=ClamavStatus("starting")):
            codes = [
                client.post("/api/platform/clamav/start", headers=super_admin_auth_headers).status_code
                for _ in range(6)
            ]
        assert codes[:5] == [202] * 5
        assert codes[5] == 429

    def test_action_is_logged(self, client, super_admin_auth_headers, caplog):
        with patch(_START, return_value=ClamavStatus("starting")), caplog.at_level("INFO"):
            client.post("/api/platform/clamav/start", headers=super_admin_auth_headers)
        assert any("clamav start requested" in r.getMessage() for r in caplog.records)

    def test_request_cannot_choose_container(self, client, super_admin_auth_headers):
        """A body/query naming a container is ignored: the service takes no arguments."""
        with patch(_START, return_value=ClamavStatus("starting")) as svc:
            client.post(
                "/api/platform/clamav/start?container=advent-db",
                json={"container": "advent-db"},
                headers=super_admin_auth_headers,
            )
        svc.assert_called_once_with()
```

- [ ] **Step 2:** Run `python -m pytest app/features/system_health/api/routes_test.py -v` → FAIL (404/Import).

- [ ] **Step 3: `routes.py`**

```python
"""System-health routes: upload capabilities and Super Admin ClamAV control."""

import logging

from flask_jwt_extended import get_jwt_identity
from flask_restx import Namespace, Resource, fields

from app import api, limiter
from app.core.shared.common_models import error_model
from app.core.shared.utils.auth import login_required, super_admin_required
from app.features.system_health.domain.clamav_status import ClamavStatusService

logger = logging.getLogger(__name__)

system_ns = Namespace("system", description="System capabilities")
platform_clamav_ns = Namespace("platform-clamav", description="ClamAV control (Super Admin)")

capabilities_response = api.model(
    "SystemCapabilities",
    {"logo_upload": fields.Boolean(description="Whether donator logo uploads can be virus-scanned right now")},
)
clamav_status_response = api.model(
    "ClamavStatus",
    {
        "state": fields.String(description="ok | starting | down | unknown"),
        "reason": fields.String(
            description=(
                "container_missing | container_stopped | unhealthy | "
                "scanner_unreachable | docker_unavailable | null"
            )
        ),
    },
)


@system_ns.route("/capabilities")
class SystemCapabilities(Resource):
    """What the app can currently do (drives UI gating)."""

    @system_ns.doc("get_system_capabilities", security="jwt")
    @system_ns.response(200, "Capabilities", capabilities_response)
    @login_required
    def get(self):
        """Return feature availability for the current moment."""
        return {"logo_upload": ClamavStatusService.get_status().available}, 200


@platform_clamav_ns.route("", strict_slashes=False)
class ClamavStatusResource(Resource):
    """Current ClamAV status (Super Admin only)."""

    @platform_clamav_ns.doc("get_clamav_status", security="jwt")
    @platform_clamav_ns.response(200, "ClamAV status", clamav_status_response)
    @platform_clamav_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Return state and diagnosed reason."""
        return ClamavStatusService.get_status(force=True).to_dict(), 200


def _log_action(action: str) -> None:
    logger.info("clamav %s requested by super admin %s", action, get_jwt_identity())


@platform_clamav_ns.route("/start")
class ClamavStart(Resource):
    """Start the ClamAV container (Super Admin only)."""

    @platform_clamav_ns.doc("start_clamav", security="jwt")
    @platform_clamav_ns.response(202, "Start requested", clamav_status_response)
    @platform_clamav_ns.response(403, "Super admin access required", error_model)
    @platform_clamav_ns.response(429, "Rate limit exceeded", error_model)
    @super_admin_required
    @limiter.limit("5 per minute")
    def post(self):
        """Start the container; returns the fresh status."""
        _log_action("start")
        return ClamavStatusService.start().to_dict(), 202


@platform_clamav_ns.route("/restart")
class ClamavRestart(Resource):
    """Restart the ClamAV container (Super Admin only)."""

    @platform_clamav_ns.doc("restart_clamav", security="jwt")
    @platform_clamav_ns.response(202, "Restart requested", clamav_status_response)
    @platform_clamav_ns.response(403, "Super admin access required", error_model)
    @platform_clamav_ns.response(429, "Rate limit exceeded", error_model)
    @super_admin_required
    @limiter.limit("5 per minute")
    def post(self):
        """Restart the container; returns the fresh status."""
        _log_action("restart")
        return ClamavStatusService.restart().to_dict(), 202
```

Falls `get_jwt_identity()` im Log `None` liefert, wird das akzeptiert (Identität ist die SuperAdmin-ID laut `AuthService.generate_tokens`).

- [ ] **Step 4: Registrierung** — in `app_factory_helpers.py` Imports ergänzen:

```python
    from app.features.system_health.api.routes import platform_clamav_ns, system_ns
```

und nach `api.add_namespace(demo_ns, path="/api/demo")`:

```python
    api.add_namespace(system_ns, path="/api/system")
    api.add_namespace(platform_clamav_ns, path="/api/platform/clamav")
```

- [ ] **Step 5:** `python -m pytest app/features/system_health -v` → PASS. Danach `python -m pytest app/features/membership/donator -q` → unverändert grün.
- [ ] **Step 6: Commit** — `git add App/Backend && git commit -m "feat(system-health): add capabilities and Super Admin ClamAV routes"`

---

### Task 4: Compose, Docs, Betrieb

**Files:**

- Modify: `App/docker-compose.yml` (clamav/backend/neu docker-proxy)
- Modify: `README.md` (Zeile 72)
- Create: `Docs/documentation/ops/clamav-operations.md`

- [ ] **Step 1: Compose ändern.** Im `backend`-Service:

```yaml
    environment:
      ...
      CLAMAV_HOST: advent-clamav
      CLAMAV_PORT: "3310"
      DOCKER_PROXY_URL: http://advent-docker-proxy:2375
      CLAMAV_CONTAINER_NAME: advent-clamav
    depends_on:
      db:
        condition: service_healthy
      clamav:
        condition: service_started
        required: false
```

Neuer Service (neben `clamav`):

```yaml
  # wollomatic/socket-proxy, digest-pinned (1.13.1), static regex allowlist:
  # inspect/start/restart of advent-clamav only (keep in sync with
  # CLAMAV_CONTAINER_NAME). Only on the internal `docker-api` network.
  docker-proxy:
    image: wollomatic/socket-proxy@sha256:3935b709275e4ec35d6ed5a5c4a1f0d01ed31eec5e7234efc3357ecd47689002
    container_name: advent-docker-proxy
    restart: unless-stopped
    user: '65534:${DOCKER_GID:-999}'
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    command:
      - '-listenip=0.0.0.0'
      - '-allowfrom=advent-backend'
      - '-allowGET=/containers/advent-clamav/json'
      - '-allowPOST=/containers/advent-clamav/(start|restart)'
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
    networks:
      - docker-api
```

Das `backend` joint zusätzlich `docker-api`; das Netz ist top-level als `docker-api: {internal: true}` deklariert (nur Backend + Proxy).

Und `backend.depends_on` braucht `docker-proxy` **nicht** (optional, Fehler werden zur Laufzeit gemeldet). Hinweis: Das `clamav`-Port-Mapping `3310:3310` bleibt unverändert (Host-Dev).

- [ ] **Step 2: Validieren** — Run (aus `App/`): `DOCKER_NETWORK=proxy docker compose config -q` → Expected: kein Output, Exit 0. (Falls `.env`-Dateien fehlen, `Backend/.env` und `Frontend/.env` temporär aus `.env.example` kopieren und danach wieder löschen.)

- [ ] **Step 3: README Zeile 72 ersetzen** durch:

```markdown
> **Donator logo uploads need a healthy ClamAV.** `docker compose up -d` starts the `clamav` service; the app boots even if it is down or still loading signatures (first start downloads them and needs internet + ~1–2 GB RAM) — the logo upload is then disabled, and a Super Admin can see the cause and start/restart the container in the Super Admin screen. Running the backend directly on the host (`make dev-backend`) needs `docker compose up -d clamav` (from `App/`); container control from the UI is unavailable there (no `DOCKER_PROXY_URL`). Uploads never skip the virus scan.
```

- [ ] **Step 4: `Docs/documentation/ops/clamav-operations.md`** mit Abschnitten: *Verhalten bei Ausfall*, *Prod-Host-Checkliste* (`free -h` ≥ ~2 GB frei; `docker stats --no-stream advent-clamav`; `curl -sI https://database.clamav.net` bzw. `docker compose logs clamav` auf freshclam-Fehler), *Statusursachen → Maßnahme* (Tabelle `container_missing`/`container_stopped`/`unhealthy`/`scanner_unreachable`/`docker_unavailable`), *Docker-Proxy-Restrisiko* (statische Regex-Allowlist: nur Inspect/Start/Restart des einen Containers, alles andere 403; Restrisiken: Proxy hält den Socket (Image-Digest-Pin), Allowlist und `CLAMAV_CONTAINER_NAME` synchron halten; Proxy nur im internen Netz `docker-api`), *Follow-ups* (Auto-Heal, Alerting).

- [ ] **Step 5: Commit** — `git add App/docker-compose.yml README.md Docs/documentation/ops/clamav-operations.md && git commit -m "chore(deploy): make ClamAV optional and add restricted docker-proxy"`

---

### Task 5: Frontend-Datenschicht (Types, Service, Hook, Locale-Keys)

**Files:**

- Modify: `App/Frontend/src/shared/constants/api.ts` (am Ende der Konstanten)
- Create: `App/Frontend/src/shared/types/systemHealth.ts`; Modify: `shared/types/index.ts` (Export)
- Create: `App/Frontend/src/shared/services/systemHealth/index.ts`, `.../systemHealthService/index.ts`, `.../systemHealthService/systemHealthService.ts`, `.../systemHealthService/systemHealthService.test.ts`
- Create: `App/Frontend/src/shared/hooks/useSystemCapabilities/{index.ts,useSystemCapabilities.ts,useSystemCapabilities.test.ts}`; Modify: `shared/hooks/index.ts`
- Modify: `App/Frontend/src/tests/handlers.ts` (Default-Handler)
- Modify: `shared/i18n/locales/shared.de.json` + `shared.en.json`

**Interfaces:**

- Produces:
  - Typen: `ClamavState = 'ok' | 'starting' | 'down' | 'unknown'`, `ClamavReason = 'container_missing' | 'container_stopped' | 'unhealthy' | 'scanner_unreachable' | 'docker_unavailable' | null`, `ClamavStatus { state: ClamavState; reason: ClamavReason }`, `SystemCapabilities { logo_upload: boolean }`
  - `systemHealthService.{getCapabilities, getClamavStatus, startClamav, restartClamav}`
  - `useSystemCapabilities(): { logoUploadAvailable: boolean }` — **unbekannt (lädt/Fehler) = `true`** (Backend ist maßgeblich und lehnt fail-closed ab)

- [ ] **Step 1: Konstanten** in `api.ts`:

```typescript
export const SYSTEM_CAPABILITIES = '/api/system/capabilities' as const
export const PLATFORM_CLAMAV = '/api/platform/clamav' as const
export const PLATFORM_CLAMAV_START = '/api/platform/clamav/start' as const
export const PLATFORM_CLAMAV_RESTART = '/api/platform/clamav/restart' as const
```

- [ ] **Step 2: Types** `systemHealth.ts` (mit JSDoc wie die Nachbardateien) und in `types/index.ts` re-exportieren (`ClamavState, ClamavReason, ClamavStatus, SystemCapabilities`).

- [ ] **Step 3: Failing Service-Test** `systemHealthService.test.ts` (MSW):

```typescript
import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { systemHealthService } from './systemHealthService'

describe('systemHealthService', () => {
  it('getCapabilities returns the payload', async () => {
    server.use(http.get('*/api/system/capabilities', () => HttpResponse.json({ logo_upload: false })))
    expect(await systemHealthService.getCapabilities()).toEqual({ logo_upload: false })
  })

  it('getClamavStatus returns state and reason', async () => {
    server.use(
      http.get('*/api/platform/clamav', () =>
        HttpResponse.json({ state: 'down', reason: 'container_stopped' })
      )
    )
    expect(await systemHealthService.getClamavStatus()).toEqual({
      state: 'down',
      reason: 'container_stopped',
    })
  })

  it('startClamav and restartClamav POST to their endpoints', async () => {
    server.use(
      http.post('*/api/platform/clamav/start', () =>
        HttpResponse.json({ state: 'starting', reason: null }, { status: 202 })
      ),
      http.post('*/api/platform/clamav/restart', () =>
        HttpResponse.json({ state: 'starting', reason: null }, { status: 202 })
      )
    )
    expect((await systemHealthService.startClamav()).state).toBe('starting')
    expect((await systemHealthService.restartClamav()).state).toBe('starting')
  })
})
```

Run: `npx vitest run src/shared/services/systemHealth` (aus `App/Frontend`) → FAIL.

- [ ] **Step 4: Service**

```typescript
/**
 * System health API service: upload capabilities and Super Admin ClamAV control.
 */

import apiService from '@shared/services/api/apiService'
import type { ClamavStatus, SystemCapabilities } from '@shared/types'
import {
  SYSTEM_CAPABILITIES,
  PLATFORM_CLAMAV,
  PLATFORM_CLAMAV_START,
  PLATFORM_CLAMAV_RESTART,
} from '@shared/constants/api'
import { unwrapApiResponse } from '@shared/utils'

export const systemHealthService = {
  /**
   * Get what the app can currently do (e.g. whether logo uploads can be scanned).
   * @returns {Promise<SystemCapabilities>} The capability flags.
   */
  getCapabilities: async (): Promise<SystemCapabilities> => {
    const response = await apiService.get<SystemCapabilities>(SYSTEM_CAPABILITIES)
    return unwrapApiResponse<SystemCapabilities>(response)
  },

  /**
   * Get the ClamAV status with diagnosed reason (Super Admin only).
   * @returns {Promise<ClamavStatus>} State and reason.
   */
  getClamavStatus: async (): Promise<ClamavStatus> => {
    const response = await apiService.get<ClamavStatus>(PLATFORM_CLAMAV)
    return unwrapApiResponse<ClamavStatus>(response)
  },

  /**
   * Start the ClamAV container (Super Admin only).
   * @returns {Promise<ClamavStatus>} The fresh status.
   */
  startClamav: async (): Promise<ClamavStatus> => {
    const response = await apiService.post<ClamavStatus>(PLATFORM_CLAMAV_START)
    return unwrapApiResponse<ClamavStatus>(response)
  },

  /**
   * Restart the ClamAV container (Super Admin only).
   * @returns {Promise<ClamavStatus>} The fresh status.
   */
  restartClamav: async (): Promise<ClamavStatus> => {
    const response = await apiService.post<ClamavStatus>(PLATFORM_CLAMAV_RESTART)
    return unwrapApiResponse<ClamavStatus>(response)
  },
}

export default systemHealthService
```

Barrels: `systemHealthService/index.ts` → `export * from './systemHealthService'` + `export { default } from './systemHealthService'`; `systemHealth/index.ts` → `export * from './systemHealthService'`. Falls `apiService.post` ohne Body nicht kompiliert, `apiService.post<ClamavStatus>(URL, {})` verwenden. Services-Barrel `shared/services/index.ts`: `export * from './systemHealth/systemHealthService'` analog zur Zeile für `donator`.

- [ ] **Step 5: Default-MSW-Handler** in `tests/handlers.ts` (im `handlers`-Array ergänzen), damit Screens, die `DonatorLogoControl` rendern, keine „unhandled request“-Warnungen erzeugen:

```typescript
  http.get('*/api/system/capabilities', async () => {
    return HttpResponse.json({ logo_upload: true })
  }),
```

- [ ] **Step 6: Failing Hook-Test + Hook.** Test `useSystemCapabilities.test.ts`:

```typescript
import { describe, it, expect } from 'vitest'
import { renderHook, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { useSystemCapabilities } from './useSystemCapabilities'

describe('useSystemCapabilities', () => {
  it('is optimistic (true) while loading', () => {
    const { result } = renderHook(() => useSystemCapabilities())
    expect(result.current.logoUploadAvailable).toBe(true)
  })

  it('reflects logo_upload=false from the API', async () => {
    server.use(http.get('*/api/system/capabilities', () => HttpResponse.json({ logo_upload: false })))
    const { result } = renderHook(() => useSystemCapabilities())
    await waitFor(() => expect(result.current.logoUploadAvailable).toBe(false))
  })

  it('stays true when the request fails (backend stays authoritative)', async () => {
    server.use(http.get('*/api/system/capabilities', () => HttpResponse.json({}, { status: 500 })))
    const { result } = renderHook(() => useSystemCapabilities())
    await new Promise((r) => setTimeout(r, 50))
    expect(result.current.logoUploadAvailable).toBe(true)
  })
})
```

Hook:

```typescript
/**
 * System capabilities hook module.
 *
 * Fetches what the app can currently do. Unknown (loading or failed) is
 * treated as "available": the backend stays authoritative and rejects an
 * unscannable upload fail-closed, so a UI-side fetch failure must never
 * lock users out of a working feature.
 */

import { useEffect, useState } from 'react'
import { systemHealthService } from '@shared/services/systemHealth/systemHealthService'

interface UseSystemCapabilitiesResult {
  logoUploadAvailable: boolean
}

/**
 * Hook exposing the current system capabilities.
 * @returns Capability flags; `logoUploadAvailable` is `false` only when the backend says so.
 */
export const useSystemCapabilities = (): UseSystemCapabilitiesResult => {
  const [logoUploadAvailable, setLogoUploadAvailable] = useState(true)

  useEffect(() => {
    let cancelled = false
    systemHealthService
      .getCapabilities()
      .then((capabilities) => {
        if (!cancelled) setLogoUploadAvailable(capabilities.logo_upload)
      })
      .catch(() => {
        // Fail open on the UI side; the backend rejects unscannable uploads.
      })
    return () => {
      cancelled = true
    }
  }, [])

  return { logoUploadAvailable }
}
```

Barrel `index.ts`: `export { useSystemCapabilities } from './useSystemCapabilities'`; in `shared/hooks/index.ts` Zeile `export { useSystemCapabilities } from './useSystemCapabilities'` ergänzen.

- [ ] **Step 7: Locale-Keys** (de + en, Struktur identisch; `localeParity.test.ts` erzwingt Parität). `errors` (neuer Block `platform`):

```json
"platform": {
  "clamav_container_missing": "Der ClamAV-Container existiert nicht.",
  "clamav_docker_unavailable": "Docker ist nicht erreichbar – der Container kann nicht gesteuert werden."
}
```

(en: "The ClamAV container does not exist." / "Docker is unreachable – the container cannot be controlled.")

Top-Level (neben `platform_stats`):

```json
"clamav_status": {
  "title": "Virenscanner (ClamAV)",
  "load_error": "ClamAV-Status konnte nicht geladen werden.",
  "state": { "ok": "Läuft", "starting": "Startet (Signaturen werden geladen)", "down": "Nicht verfügbar", "unknown": "Unbekannt" },
  "reason": {
    "container_missing": "Der Container existiert nicht. Mit docker compose up -d clamav anlegen.",
    "container_stopped": "Der Container ist gestoppt. Mit „Starten“ hochfahren.",
    "unhealthy": "Der Container läuft, ist aber nicht gesund (Signatur-Download oder zu wenig RAM prüfen).",
    "scanner_unreachable": "Der Scanner antwortet nicht.",
    "docker_unavailable": "Docker-Proxy nicht erreichbar – Status und Steuerung eingeschränkt."
  },
  "start": "Starten",
  "restart": "Neu starten",
  "restart_confirm_title": "ClamAV neu starten? Uploads sind währenddessen deaktiviert.",
  "action_success": "Anfrage gesendet.",
  "action_error": "Aktion fehlgeschlagen.",
  "logo_upload_disabled": "Logo-Upload ist deaktiviert, solange der Virenscanner nicht verfügbar ist."
}
```

(en-Entsprechung: Title "Virus scanner (ClamAV)", States "Running / Starting (loading signatures) / Unavailable / Unknown", Reasons analog englisch, Buttons "Start" / "Restart", "Restart ClamAV? Uploads are disabled meanwhile.", "Request sent.", "Action failed.", "Logo upload is disabled while the virus scanner is unavailable.")

- [ ] **Step 8:** `npx vitest run src/shared src/tests` → PASS (inkl. `localeParity`). `npm run lint:structure` → grün.
- [ ] **Step 9: Commit** — `git add App/Frontend && git commit -m "feat(system-health): add frontend service, hook and locale keys"`

---

### Task 6: Logo-Upload deaktivieren

**Files:**

- Modify: `App/Frontend/src/screens/DonatorManagementScreen/components/DonatorForm/components/DonatorLogoControl/DonatorLogoControl.tsx`
- Create: `.../DonatorLogoControl/DonatorLogoControl.test.tsx`

**Interfaces:**

- Consumes: `useSystemCapabilities` (Task 5)

- [ ] **Step 1: Failing Test** `DonatorLogoControl.test.tsx`:

```typescript
import { describe, it, expect } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { App } from 'antd'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import i18n from '@shared/i18n/i18n'
import { server } from '@/tests/mswServer'
import { DonatorLogoControl } from './DonatorLogoControl'
import type { Donator } from '@shared/types/donator'

/**
 * Test wrapper providing i18n and antd App context.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

const donator = { id: 1, name: 'Test', has_logo: false } as Donator

describe('DonatorLogoControl', () => {
  it('enables the upload button when logo uploads are available', async () => {
    render(<DonatorLogoControl donator={donator} />, { wrapper: TestWrapper })
    const button = screen.getByRole('button', { name: /PNG, JPG|SVG/ })
    expect(button).toBeEnabled()
  })

  it('disables the upload button when the scanner is unavailable', async () => {
    server.use(http.get('*/api/system/capabilities', () => HttpResponse.json({ logo_upload: false })))
    render(<DonatorLogoControl donator={donator} />, { wrapper: TestWrapper })
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /PNG, JPG|SVG/ })).toBeDisabled()
    })
  })
})
```

Run: `npx vitest run src/screens/DonatorManagementScreen/components/DonatorForm/components/DonatorLogoControl` → zweiter Test FAIL. (Der Button-Name kommt aus `donators.form.logo_upload_hint`; falls die DE-Locale den Text anders formuliert, den Regex im Test an die tatsächliche Übersetzung anpassen — die i18n-Instanz in Tests ist echt.)

- [ ] **Step 2: Implementierung.** In `DonatorLogoControl.tsx`: `import { Tooltip } from 'antd'` (zu den antd-Imports), `import { useDonatorLogo, useSystemCapabilities } from '@shared/hooks'`, im Body `const { logoUploadAvailable } = useSystemCapabilities()`, und das Upload-Element ersetzen durch:

```tsx
      <Tooltip title={logoUploadAvailable ? undefined : t('clamav_status.logo_upload_disabled')}>
        <span>
          <Upload
            accept=".png,.jpg,.jpeg,.svg"
            showUploadList={false}
            beforeUpload={handleUpload}
            disabled={!logoUploadAvailable}
            data-testid="donator-logo-input"
          >
            <Button icon={<UploadOutlined />} disabled={!logoUploadAvailable}>
              {t('donators.form.logo_upload_hint')}
            </Button>
          </Upload>
        </span>
      </Tooltip>
```

(`<span>` damit der Tooltip auch auf dem disabled Button auslöst.) JSDoc des Moduls um den Satz „Upload is disabled when the backend reports the virus scanner as unavailable.“ ergänzen.

- [ ] **Step 3:** Test grün; zusätzlich `npx vitest run src/screens/DonatorManagementScreen` → PASS (bestehende Tests nutzen den Default-Handler aus Task 5).
- [ ] **Step 4: Commit** — `git commit -am "feat(donator): disable logo upload when the virus scanner is unavailable"` (neue Testdatei vorher `git add`).

---

### Task 7: ClamavStatusPanel im SuperAdminScreen

**Files:**

- Create: `App/Frontend/src/screens/SuperAdminScreen/components/ClamavStatusPanel/{ClamavStatusPanel.tsx,ClamavStatusPanel.styles.ts,ClamavStatusPanel.test.tsx,index.ts}`
- Modify: `.../SuperAdminScreen/components/index.ts`, `.../SuperAdminScreen/SuperAdminScreen.tsx`
- Modify: `.../SuperAdminScreen/SuperAdminScreen.test.tsx` (falls es auf unbehandelte Requests prüft: Default-Handler für `*/api/platform/clamav` ergänzen)

**Interfaces:**

- Consumes: `systemHealthService`, `ClamavStatus`, Locale-Keys `clamav_status.*` (Task 5)

Verhalten: lädt Status; Tag-Farbe nach `state`; zeigt `reason`-Text; Buttons „Starten“ (aktiv bei `down|unknown`, `loading` während Aufruf) und „Neu starten“ (mit `Popconfirm`, aktiv wenn nicht `starting`); nach Aktion pollt alle 3 s bis `state === 'ok'` (Abbruch beim Unmount); Fehler über `translateApiError`; **kein** Anzeigen von `error.message`.

- [ ] **Step 1: Failing Tests** `ClamavStatusPanel.test.tsx`:

```typescript
import { describe, it, expect } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { App } from 'antd'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import i18n from '@shared/i18n/i18n'
import { server } from '@/tests/mswServer'
import { ClamavStatusPanel } from './ClamavStatusPanel'

/**
 * Test wrapper providing i18n and antd App context.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

const status = (state: string, reason: string | null = null) =>
  http.get('*/api/platform/clamav', () => HttpResponse.json({ state, reason }))

describe('ClamavStatusPanel', () => {
  it('shows a running scanner without a start button', async () => {
    server.use(status('ok'))
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    expect(await screen.findByText(i18n.t('clamav_status.state.ok', { ns: 'shared' }))).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: i18n.t('clamav_status.start', { ns: 'shared' }) })).toBeNull()
  })

  it('shows the diagnosed reason when down', async () => {
    server.use(status('down', 'container_stopped'))
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    expect(
      await screen.findByText(i18n.t('clamav_status.reason.container_stopped', { ns: 'shared' }))
    ).toBeInTheDocument()
  })

  it('starts the container and refreshes the status', async () => {
    let started = false
    server.use(
      http.get('*/api/platform/clamav', () =>
        HttpResponse.json(
          started
            ? { state: 'starting', reason: null }
            : { state: 'down', reason: 'container_stopped' }
        )
      ),
      http.post('*/api/platform/clamav/start', () => {
        started = true
        return HttpResponse.json({ state: 'starting', reason: null }, { status: 202 })
      })
    )
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    const button = await screen.findByRole('button', {
      name: i18n.t('clamav_status.start', { ns: 'shared' }),
    })
    fireEvent.click(button)
    expect(
      await screen.findByText(i18n.t('clamav_status.state.starting', { ns: 'shared' }))
    ).toBeInTheDocument()
  })

  it('shows a translated error when the action fails', async () => {
    server.use(
      status('down', 'container_stopped'),
      http.post('*/api/platform/clamav/start', () =>
        HttpResponse.json({ error_code: 'platform.clamav_docker_unavailable' }, { status: 500 })
      )
    )
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    fireEvent.click(
      await screen.findByRole('button', { name: i18n.t('clamav_status.start', { ns: 'shared' }) })
    )
    await waitFor(() => {
      expect(
        screen.getByText(i18n.t('errors.platform.clamav_docker_unavailable', { ns: 'shared' }))
      ).toBeInTheDocument()
    })
  })

  it('shows a load error when the status request fails', async () => {
    server.use(http.get('*/api/platform/clamav', () => HttpResponse.json({}, { status: 500 })))
    render(<ClamavStatusPanel />, { wrapper: TestWrapper })
    expect(
      await screen.findByText(i18n.t('clamav_status.load_error', { ns: 'shared' }))
    ).toBeInTheDocument()
  })
})
```

Run: `npx vitest run src/screens/SuperAdminScreen/components/ClamavStatusPanel` → FAIL.

- [ ] **Step 2: Komponente**

```tsx
/**
 * ClamavStatusPanel Component
 * Super Admin panel showing the ClamAV virus scanner status with the diagnosed
 * reason and start/restart controls. Polls until the scanner is ok after an action.
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Alert, App, Button, Card, Popconfirm, Space, Tag, Typography } from 'antd'
import { PlayCircleOutlined, ReloadOutlined } from '@ant-design/icons'
import { systemHealthService } from '@shared/services/systemHealth/systemHealthService'
import { translateApiError } from '@shared/utils'
import type { ClamavState, ClamavStatus } from '@shared/types'
import * as styles from './ClamavStatusPanel.styles'

const POLL_INTERVAL_MS = 3000

const STATE_COLOR: Record<ClamavState, string> = {
  ok: 'success',
  starting: 'processing',
  down: 'error',
  unknown: 'default',
}

/**
 * ClamavStatusPanel - shows ClamAV status/reason and lets a Super Admin start or restart it.
 * @returns The ClamAV status panel.
 */
export function ClamavStatusPanel() {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const [status, setStatus] = useState<ClamavStatus | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [polling, setPolling] = useState(false)
  const mounted = useRef(true)

  const refresh = useCallback(async () => {
    try {
      const next = await systemHealthService.getClamavStatus()
      if (!mounted.current) return
      setStatus(next)
      setLoadError(null)
      if (next.state === 'ok') setPolling(false)
    } catch (error: unknown) {
      if (mounted.current) setLoadError(translateApiError(error, t('clamav_status.load_error')))
    }
  }, [t])

  useEffect(() => {
    mounted.current = true
    refresh()
    return () => {
      mounted.current = false
    }
  }, [refresh])

  useEffect(() => {
    if (!polling) return undefined
    const id = setInterval(refresh, POLL_INTERVAL_MS)
    return () => clearInterval(id)
  }, [polling, refresh])

  /**
   * Runs a start/restart action and begins polling for the result.
   * @param action - The service call to run.
   */
  const run = async (action: () => Promise<ClamavStatus>) => {
    setBusy(true)
    try {
      setStatus(await action())
      setPolling(true)
      message.success(t('clamav_status.action_success'))
    } catch (error: unknown) {
      message.error(translateApiError(error, t('clamav_status.action_error')))
    } finally {
      setBusy(false)
    }
  }

  if (loadError) {
    return <Alert title={loadError} type="error" showIcon style={styles.alert} />
  }
  if (!status) return null

  const canStart = status.state === 'down' || status.state === 'unknown'
  const canRestart = status.state !== 'starting'

  return (
    <Card title={t('clamav_status.title')} style={styles.card}>
      <Space direction="vertical" size="small">
        <Tag color={STATE_COLOR[status.state]}>{t(`clamav_status.state.${status.state}`)}</Tag>
        {status.reason && (
          <Typography.Text type="secondary">{t(`clamav_status.reason.${status.reason}`)}</Typography.Text>
        )}
        <Space>
          {canStart && (
            <Button
              icon={<PlayCircleOutlined />}
              loading={busy}
              onClick={() => run(systemHealthService.startClamav)}
            >
              {t('clamav_status.start')}
            </Button>
          )}
          {canRestart && status.state !== 'unknown' && (
            <Popconfirm
              title={t('clamav_status.restart_confirm_title')}
              onConfirm={() => run(systemHealthService.restartClamav)}
            >
              <Button icon={<ReloadOutlined />} loading={busy}>
                {t('clamav_status.restart')}
              </Button>
            </Popconfirm>
          )}
        </Space>
      </Space>
    </Card>
  )
}
```

Hinweis zum Test „shows a translated error“: `translateApiError` löst `errors.platform.clamav_docker_unavailable` auf; die Meldung erscheint als antd-`message` im DOM. Test „starts…“: nach `fireEvent.click` setzt `run` den Status auf `starting`.

`ClamavStatusPanel.styles.ts`:

```typescript
/**
 * ClamavStatusPanel Component Styles
 *
 * Colocated styles for the ClamavStatusPanel component.
 */

/**
 * Panel card - bottom margin to separate from the sections below
 */
export const card = {
  marginBottom: 16,
} as const

/**
 * Error alert - bottom margin to match the card spacing
 */
export const alert = {
  marginBottom: 16,
} as const
```

`index.ts`: `export { ClamavStatusPanel } from './ClamavStatusPanel'`. In `components/index.ts` ergänzen: `export { ClamavStatusPanel } from './ClamavStatusPanel'`. In `SuperAdminScreen.tsx`: Import und `<ClamavStatusPanel />` direkt nach `<UsageStatsPanel />`; JSDoc-Satz „plus the ClamAV virus-scanner status/control panel“ ergänzen.

- [ ] **Step 3: Tests grün** — `npx vitest run src/screens/SuperAdminScreen` → PASS. Falls `SuperAdminScreen.test.tsx` am neuen, nicht gemockten Request scheitert, dort `http.get('*/api/platform/clamav', …)` analog zu den bestehenden Handlern ergänzen.
- [ ] **Step 4: Commit** — `git add App/Frontend && git commit -m "feat(system-health): add ClamAV status panel to the Super Admin screen"`

---

### Task 8: Gesamtverifikation

- [ ] **Step 1: Backend** (aus `App/Backend`): `python -m pytest app/features/system_health app/features/membership/donator app/core -q` → alle grün. Dann Lints laut Repo (`ruff check app`, `mypy app` bzw. die in `pre-commit-quality_check` genannten Befehle; `python ../../scripts/check_project_structure.py` falls im Repo-Root vorhanden — Pfad vorher mit `ls` prüfen).
- [ ] **Step 2: Frontend** (aus `App/Frontend`): `npm run lint`, `npm run lint:structure`, `npx tsc --noEmit`, `npx vitest run` → grün.
- [ ] **Step 3: Compose-Smoke** (aus `App/`): `docker compose config -q`; manuell mit gestopptem `clamav`: `docker compose up -d db backend docker-proxy` → Backend wird `running`, `curl -s localhost:5000/api/system/capabilities` ohne Token = 401 (Server lebt).
- [ ] **Step 4:** Skill `pre-commit-quality_check` ausführen, dann `superpowers:verification-before-completion`, danach `superpowers:finishing-a-development-branch` (PR gegen `dev`, Scope-Konvention der Commits beachten).
