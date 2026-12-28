# ClamAV Betrieb

ClamAV ist eine **optionale** Laufzeitabhängigkeit: Das Backend startet auch dann, wenn der `clamav`-Container fehlt, gestoppt ist oder noch Signaturen lädt. Spezifikation: [`specs/2026-10-01-clamav-optional-design.md`](../specs/2026-10-01-clamav-optional-design.md).

**Voraussetzung:** Docker Compose >= 2.20 (`depends_on.clamav.required: false` wird von älteren Versionen nicht unterstützt).

## Verhalten bei Ausfall

- Backend und alle übrigen Funktionen laufen weiter; `backend.depends_on.clamav` ist `service_started` mit `required: false`.
- Der Logo-Upload für Donatoren ist deaktiviert, solange ClamAV nicht `ok` meldet. Uploads werden **nie** ohne Virenscan akzeptiert.
- Beim ersten Start lädt ClamAV die Signaturen herunter (`state: starting`, kein Fehler). Das braucht Internetzugang und dauert einige Minuten.
- Ein Super Admin sieht Status und Ursache im Super-Admin-Screen und kann den Container dort starten bzw. neu starten (über den `docker-proxy`).

## Prod-Host-Checkliste

- Freier Arbeitsspeicher: `free -h` — mindestens ca. 2 GB frei (ClamAV braucht ca. 1–2 GB RAM).
- Ressourcenverbrauch: `docker stats --no-stream advent-clamav`
- Signatur-Updates möglich: `curl -sI https://database.clamav.net` bzw. `docker compose logs clamav` (aus `App/`) auf freshclam-Fehler prüfen.
- Docker-Gruppe des Hosts: `getent group docker`; die GID als `DOCKER_GID` in `App/.env` setzen (Default 999; das Deploy-Workflow setzt sie automatisch). Der `docker-proxy` läuft als `65534:${DOCKER_GID}` und braucht darüber Zugriff auf `/var/run/docker.sock`.

## Statusursachen und Maßnahmen

| `reason` | Bedeutung | Maßnahme |
| --- | --- | --- |
| `container_missing` | Container `advent-clamav` existiert nicht | `docker compose up -d clamav` (aus `App/`) |
| `container_stopped` | Container existiert, läuft aber nicht | Im Super-Admin-Screen starten oder `docker compose up -d clamav` |
| `unhealthy` | Container läuft, Healthcheck schlägt fehl | Neustart im Super-Admin-Screen; `docker compose logs clamav` prüfen (Signaturen, RAM) |
| `scanner_unreachable` | clamd antwortet nicht auf PING (bzw. kein Docker-Proxy konfiguriert, z. B. `make dev-backend`) | Netzwerk/Port 3310 prüfen, `docker compose up -d clamav` |
| `docker_unavailable` | Docker-Proxy nicht erreichbar oder Aufruf abgelehnt (403), Containerstatus unbekannt | `docker compose ps docker-proxy` und `docker compose logs docker-proxy` prüfen; ein 403 bedeutet, dass die Allowlist den Aufruf blockiert hat (z. B. `CLAMAV_CONTAINER_NAME` weicht vom Namen in der Allowlist ab); eine falsche `DOCKER_GID` führt dagegen dazu, dass der Proxy den Docker-Socket nicht öffnen kann ("permission denied" in den Proxy-Logs, 5xx vom Proxy) |

## Docker-Proxy und Restrisiko

Der Service `docker-proxy` (`wollomatic/socket-proxy`, per Digest gepinnt, Version 1.13.1) ist die einzige Komponente mit Zugriff auf den Docker-Socket. Das Backend bekommt **keinen** Socket, sondern spricht nur über `DOCKER_PROXY_URL` mit dem Proxy.

- Der Proxy lehnt alles ab, was nicht in der Regex-Allowlist steht (Antwort 403). Die Allowlist steht statisch in `App/docker-compose.yml` und umfasst genau drei Aufrufe: `GET /containers/advent-clamav/json`, `POST /containers/advent-clamav/start`, `POST /containers/advent-clamav/restart`.
- Nur das Backend darf den Proxy ansprechen (`-allowfrom=advent-backend`). Er hängt ausschließlich im `internal: true`-Netz `docker-api` (nur Backend und Proxy) und ist nicht auf den Host veröffentlicht.
- Der `:ro`-Mount des Sockets schränkt API-Aufrufe **nicht** ein; die Einschränkung kommt allein von der Allowlist.
- Der Proxy läuft als `65534:${DOCKER_GID}` mit `read_only`, `cap_drop: ALL` und `no-new-privileges`.

**Restrisiko:** Ein kompromittiertes Backend kann nur den einen konfigurierten Container inspizieren, starten und neu starten; jeden anderen API-Endpunkt lehnt der Proxy ab. Verbleibend:

- Der Proxy hält den Docker-Socket. Ein Supply-Chain-Angriff auf das Proxy-Image wäre kritisch, daher der Digest-Pin. Beim Update des Images Digest bewusst erneuern und die Flags (`-allow*`, `-allowfrom`) gegen die README der neuen Version prüfen.
- Die Allowlist und `CLAMAV_CONTAINER_NAME` (sowie `container_name` des `clamav`-Service) müssen gemeinsam geändert werden. Die Allowlist ist absichtlich statisch, damit ein kompromittiertes Backend sie nicht erweitern kann.

## Follow-ups

- Auto-Heal: Container bei `unhealthy` automatisch neu starten.
- Alerting (Mail/Push), wenn ClamAV `down` ist.
