# ClamAV als optionale Abhängigkeit — Design

Stand: 2026-10-01 · Branch: `feat/clamav-optional` (von `origin/dev`)

## Problem

Der ClamAV-Container (AT-159) ist eine harte Abhängigkeit: `backend` hat
`depends_on: clamav: condition: service_healthy`. Fällt ClamAV aus oder wird
nicht healthy (Signatur-Download, `start_period: 90s`, ca. 1–2 GB RAM,
Internet-Egress beim ersten Deploy), startet das Backend nicht — die ganze App
ist down, obwohl nur der Donator-Logo-Upload ClamAV braucht.

## Ziele

1. Das Backend startet unabhängig vom ClamAV-Zustand.
2. Ist ClamAV nicht verfügbar, ist der Logo-Upload deaktiviert (UI + API). Der
   Upload bleibt **fail-closed**: es wird nie ungescannt gespeichert.
3. Superadmins sehen in der App den ClamAV-Status inkl. Ursache und können den
   Container starten bzw. neu starten.

## Nicht-Ziele

- Stoppen des Containers über die UI.
- Auto-Heal (App startet ClamAV selbstständig) — Restart-Schleifen-Risiko bei
  Ursachen wie RAM/Egress; `restart: unless-stopped` fängt Abstürze bereits ab.
- Alerting (Mail/Push bei „down“) — eigenes Follow-up-Ticket.
- Änderungen am Scan-Verhalten selbst (`scan_for_viruses` bleibt allowlist-basiert).

## Design

### 1. Docker Compose (`App/docker-compose.yml`)

- `backend.depends_on.clamav`: `condition: service_started`, `required: false`.
- Neuer Service `docker-proxy` (`wollomatic/socket-proxy`, per Digest gepinnt,
  Version 1.13.1; Regex-Allowlist, alles Nicht-Erlaubte wird mit 403 abgelehnt):
  - Allowlist exakt: `GET ^/containers/advent-clamav/json$`,
    `POST ^/containers/advent-clamav/(start|restart)$` (statisch in der
    Compose-Datei; muss mit `CLAMAV_CONTAINER_NAME` synchron gehalten werden).
  - `-allowfrom=advent-backend`: nur das Backend darf den Proxy ansprechen.
  - Läuft als `65534:${DOCKER_GID}` (Docker-Gruppe des Hosts), `read_only`,
    `cap_drop: ALL`, `no-new-privileges`.
  - `/var/run/docker.sock` gemountet (`:ro` schränkt API-Aufrufe nicht ein, das
    tut nur die Allowlist); eigenes `internal: true`-Netz `docker-api`, in dem
    nur Backend und Proxy hängen; kein `ports:`-Mapping.
- `backend.environment`: `DOCKER_PROXY_URL=http://advent-docker-proxy:2375`,
  `CLAMAV_CONTAINER_NAME=advent-clamav`.
- **Restrisiko (dokumentieren):** Ein kompromittiertes Backend kann nur den
  einen konfigurierten Container inspizieren, starten und neu starten; jeder
  andere API-Endpunkt wird vom Proxy abgelehnt. Verbleibend: Der Proxy hält den
  Docker-Socket (Supply-Chain des Proxy-Images, daher Digest-Pin), und
  Allowlist sowie `CLAMAV_CONTAINER_NAME` müssen synchron gehalten werden.

### 2. Backend

**`ClamavStatusService`** (neues Modul im Feature `app/features/system_health/`;
Ordner nach `project-structure.md` BE-1..3):

- `PING` via `clamd.ClamdNetworkSocket`, Ergebnis wenige Sekunden gecacht.
- Mit erreichbarem Docker-Proxy zusätzlich Container-Inspect.
- Liefert `{state, reason}`:
  - `state`: `ok` | `starting` | `down` | `unknown`
  - `reason`: `container_missing` | `container_stopped` | `unhealthy` |
    `scanner_unreachable` | `docker_unavailable` | `null`
- Signatur-Ladephase (Container läuft, Health `starting`) ist `starting`, kein
  Fehler.
- Ohne Docker-Proxy (z. B. `make dev-backend`) degradiert der Service auf
  reinen PING: `ok` oder `down` mit `scanner_unreachable`.

**Endpunkte:**

| Route | Zugriff | Zweck |
|---|---|---|
| `GET /api/system/capabilities` | jeder eingeloggte Nutzer | `{logo_upload: bool}` |
| `GET /api/platform/clamav` | Superadmin | `{state, reason}` |
| `POST /api/platform/clamav/start` | Superadmin | Container starten |
| `POST /api/platform/clamav/restart` | Superadmin | Container neu starten |

- Start/Restart: Rate-Limit, Audit-Log-Eintrag (wer, wann, Aktion), nur der
  per `CLAMAV_CONTAINER_NAME` konfigurierte Container — kein Container-Name aus
  dem Request.
- Upload-Route: bei `state != ok` HTTP 500 mit unverändertem `error_code`
  `donator.logo_scan_unavailable` (bestehendes `DatabaseError`-Mapping; das
  Frontend übersetzt über den `error_code`) (fail-closed bleibt).
- Neue `error_code`s (`platform.clamav_*`) mit Übersetzungen in
  `shared.de.json` und `shared.en.json` (AGENTS.md §5).

### 3. Frontend

- `DonatorLogoControl`: Upload deaktiviert, wenn `capabilities.logo_upload`
  false ist; Tooltip erklärt „Virenscanner nicht verfügbar“. Fehler laufen über
  `translateApiError`.
- `SuperAdminScreen`: neues `ClamavStatusPanel` (eigener Ordner + `index.ts`,
  AGENTS.md §6): Status, übersetzte Ursache, Buttons „Starten“ /
  „Neu starten“ (mit Bestätigungsdialog), Polling bis `ok`.
- Alle Strings in `shared.de.json` und `shared.en.json`.

### 4. Tests

- Backend: Statusservice (gemocktes clamd + Docker-Client, alle
  `state`/`reason`-Kombinationen), Routen-Autorisierung (nur Superadmin),
  Upload → 500 + `error_code` bei `down`, Rate-Limit, kein Request-gesteuerter Containername.
- Frontend: Vitest + MSW — Upload deaktiviert, Panel-Zustände, Start/Restart-Flow.
- Compose: `docker compose config` validiert; Backend startet ohne ClamAV.

### 5. Doku & Betrieb

- `README.md`: Hinweis ändern von „Upload schlägt fehl“ auf „Upload deaktiviert,
  App läuft“.
- Betriebsabschnitt: Prod-Host prüfen — freier RAM (ca. 1–2 GB für ClamAV,
  `free -h`), Egress zu `database.clamav.net` (Signatur-Download), Hinweis auf
  das Proxy-Restrisiko.

## Abweichungen (Stand der Umsetzung)

- Upload bei nicht verfügbarem Scanner liefert HTTP 500 (nicht 503) mit
  `error_code` `donator.logo_scan_unavailable`: bestehendes
  `DatabaseError`-Mapping, das Frontend übersetzt über den `error_code`.
- Audit-Eintrag der Start/Restart-Aktion ist ein `logger.info` mit Akteur-ID,
  da es keine Audit-Infrastruktur gibt.
- Backend-Konfiguration über `DOCKER_PROXY_URL` statt `DOCKER_HOST`.
- Proxy ist `wollomatic/socket-proxy` (Regex-Allowlist, per Digest gepinnt)
  statt Tecnativa.
- Das Statusmodul liegt in `app/features/system_health/`.

## Offene Punkte

Keine. Auto-Heal und Alerting werden als Follow-up-Tickets erfasst.
