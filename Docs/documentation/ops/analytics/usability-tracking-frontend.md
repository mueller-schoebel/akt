# Usability-Tracking im Admin-Frontend: Umsetzung und Betrieb (AT-267, AT-268)

Umsetzung des Konzepts in `App/Frontend`. Nur die Verwaltungsoberfläche ist
instrumentiert; die Customer-PWA ist bewusst ausgenommen (AT-328, Entscheidung E4).

## 1. Standardverhalten: aus

Ohne Konfiguration passiert **nichts**: kein Script-Tag, kein Request, kein `localStorage`, kein Cookie. Tracking
ist nur aktiv, wenn **alle** Bedingungen erfüllt sind (`readAnalyticsConfig`):

| Bedingung | Quelle |
| --- | --- |
| Produktions-Build (`vite build`) | `import.meta.env.PROD`, damit nie in Dev und Tests |
| Flag exakt `true` | `VITE_ANALYTICS_ENABLED` |
| Plausible Website-ID (UUID-artig) | `VITE_ANALYTICS_WEBSITE_ID` |
| Script-URL: absoluter Pfad `/...` oder `https://...` | `VITE_ANALYTICS_SCRIPT_URL` |

`http://` und `//host/...` werden abgewiesen. Die Variablen werden zur Build-Zeit eingebettet (siehe
[Frontend-Konfiguration](../devops/environment/frontend/configuration.md)); `Dockerfile` und `docker-compose.yml`
reichen sie als Build-Args durch (Default: aus). Die Weitergabe in `.github/deploy.yml.template` ist bewusst noch
**nicht** verdrahtet (siehe Abschnitt 6).

## 2. Architektur

Ordner `src/shared/services/analytics/analyticsService/`:

| Datei | Aufgabe |
| --- | --- |
| `analyticsCatalog.ts` | Einzige Quelle: Event-Katalog, geschlossene Wertemengen, erlaubte Seitenpfade |
| `analyticsProperties.ts` | Laufzeitfilter (Allowlist), Pfad-Normalisierung |
| `analyticsConfig.ts` | Flag-/Env-Auswertung |
| `analyticsBuckets.ts` | `toCountBucket` (`0`, `1-3`, `4-10`, `11-50`, `>50`) |
| `analyticsService.ts` | `trackEvent`, `trackPageView`, `setSuppressed`, lazy Script-Injektion |

Verwendung: `analyticsService.trackEvent('draw_started', { is_rerun: false })`.

**Allowlist, doppelt abgesichert:**

- *Compile-Zeit:* `trackEvent<N>(name, ...args)` leitet Namen und Properties aus `EVENT_CATALOG` und
  `PROPERTY_VALUES` ab. Unbekannte Events, fremde Schlüssel oder Werte außerhalb der Menge sind Typfehler;
  `error_code` ist als `${string}.${string}` typisiert, Zahlen sind nirgends erlaubt.
- *Laufzeit:* `sanitizeEventProps` verwirft unbekannte Events (nichts wird gesendet) sowie unbekannte Schlüssel
  und Werte (Event geht ohne sie raus). Abgewiesen werden zusätzlich rohe Zahlen, Strings mit `@`, Strings über
  64 Zeichen und `error_code`-Werte, die kein punktseparierter Code sind (also rohe Meldungen). Im Dev-Build gibt es
  `console.warn` ohne den abgewiesenen Wert; geworfen wird nie. Die Prüfung läuft auch bei ausgeschaltetem Flag,
  damit Fehler schon beim Entwickeln auffallen.

**Script:** wird erst beim ersten Event injiziert (`defer`), mit `data-auto-track="false"`,
`data-do-not-track="true"` (Do-Not-Track wird **respektiert**), `data-exclude-search="true"` und
`data-exclude-hash="true"`. Events vor dem Laden werden (max. 50) gepuffert; schlägt das Laden fehl, wird still
aufgegeben. Seitenaufrufe senden ein Routenmuster als `url` (`/items`, nie IDs oder Query).

Die App hat keinen URL-Router; als Route gilt der aktive Navigations-Tab (`usePageViewTracking` in
`AuthenticatedShell`). Demo-Organisationen werden über `setSuppressed` nicht getrackt (E9).

## 3. Umgesetzte Events

Zentral in `@components/EntityList` (kein Screen instrumentiert eigene Listen) und in `useFormTracking`:

| Event | Auslöser | Properties |
| --- | --- | --- |
| `draw_started` / `draw_completed` | `DrawResults` | `is_rerun` (`true` = Force-Re-Run nach Bestätigung) |
| `draw_failed` | Fehler beim Start | `error_code` |
| `form_opened` / `form_submitted` / `form_abandoned` | Formular-Modal in `EntityList`, `BlockCreationModal` | `form`, `mode` |
| `form_validation_failed` | `onFinishFailed` der Formulare | `form`, `fields_invalid_bucket` |
| `export_menu_opened` / `export_used` | `ExportButton`, `PersonExportAction` | `export_type` bei `export_used` |
| `list_search_used` | Suche, einmal je Suchsitzung, ohne Suchtext | `list` |
| `list_sort_changed` | Sortierung | `list`, `sort_key` (Whitelist, sonst `other`), `sort_order` |
| `list_page_changed` | Seitenwechsel | `list`, `page_bucket` |
| `api_error` | `translateApiError` (jeder übersetzte API-Fehler) | `error_code`, `status_class` |

Formulare: `items`, `donators`, `customers`, `winning_numbers`, `blocks`. "Reporting geöffnet" ergibt sich aus dem
Seitenaufruf `/dashboard` bzw. `/draw`. Nicht umgesetzt (Backlog, siehe Konzept 3.2): `donor_import_*`,
`ticket_bulk_generate_used`, `dashboard_chart_viewed`, `year_switched`, `draw_result_edited`.

### 3.1 `api_error` (AT-269)

`translateApiError` meldet jeden übersetzten `ApiError` über `trackApiError`
(`shared/utils/apiErrorTracking.ts`). Der Rückgabewert von `translateApiError` bleibt unverändert; ein Fehler im
Tracker wird verschluckt.

- **Properties:** nur `error_code` (dot-namespaced, ohne Code `unknown.error`) und `status_class` (`400`, `401`,
  `403`, `404`, `409`, `422`, `429`, `4xx` für übrige 4xx, `5xx`, `network` ohne HTTP-Status). Nie `message`,
  `details`, URL, IDs oder Response-Body.
- **Kein Doppelzählen:** dieselbe `ApiError`-Instanz wird einmal gezählt (mehrfaches Übersetzen); gleicher Code
  plus Statusklasse innerhalb von 5 s zählt einmal (Retry-Schleifen, wiederholte Klicks).
- **Erwartete Kontrollfluss-Fehler** (z. B. `draw.already_exists` mit Bestätigungsdialog) werden mitgezählt; die
  Auswertung kann sie über den Code ausfiltern. Ein stiller Token-Refresh läuft nicht über `translateApiError` und
  erzeugt kein Event; ein 401 nach gescheitertem Refresh oder falschem Login wird gezählt.
- **Backend:** strukturiertes Request-Logging mit `status_code` und `duration_ms` existiert bereits
  (`register_request_logging_hooks`, Event `api.request`); langsame Endpunkte und 4xx/5xx-Raten lassen sich im
  Log-Sink auswerten. Es wurde bewusst kein zusätzlicher Backend-Code ergänzt.

## 4. CSP und Reverse Proxy

Die CSP in `App/Frontend/nginx/security-headers.conf` (`script-src 'self'`, `connect-src 'self'`) bleibt **unverändert**, solange der
Tracker über dieselbe Origin ausgeliefert wird, wie im Konzept (Abschnitt 6) vorgesehen:

- Caddy-Route auf der App-Domain, z. B. `handle_path /analytics/* { reverse_proxy umami:3000 }`, plus
  `BASE_PATH=/analytics` bzw. Skriptname (`TRACKER_SCRIPT_NAME`) in Umami. Dann
  `VITE_ANALYTICS_SCRIPT_URL=/analytics/script.js`; der Tracker sendet an `/analytics/api/send` derselben Origin.
- Nur wenn ein **separater Host** nötig ist, genau diese Origin (nicht `*`) in `script-src` und `connect-src` des
  **VPS**-Servers ergänzen, nie global im Repo. Die Repo-CSP bleibt streng.

## 5. Runbook für den Menschen: Funnels in Umami

Voraussetzung ist die laufende Instanz (AT-266). Der Code legt keine Funnels an.

1. Website-Eintrag "Produktion" anlegen, die ID in `VITE_ANALYTICS_WEBSITE_ID` übernehmen.
2. In Umami unter *Reports → Funnel* anlegen (Menüführung je nach Version prüfen, Fenster z. B. 30 Minuten):
   - **Auslosung:** Schritt 1 Event `draw_started`, Schritt 2 Event `draw_completed`. Zusätzlich je ein Filter auf
     `is_rerun = true`/`false`, um Erstlauf und Force-Re-Run zu trennen.
   - **Preisanlage:** Schritt 1 `form_opened`, Schritt 2 `form_submitted`, beide mit Filter `form = items`;
     Abbruchquote ergänzend aus `form_abandoned` und `form_validation_failed`.
3. **Top-Fehlercodes:** *Reports → Events* (bzw. Insights, je nach Version) mit Zeitraum (z. B. letzte 7/30 Tage),
   Event `api_error`, Gruppierung nach Property `error_code`; als zweite Ansicht nach `status_class`, um 4xx
   (Nutzerfehler/Validierung) von `5xx`/`network` (Betrieb) zu trennen. Als gespeicherte Ansicht ablegen und
   `draw.already_exists` bei Bedarf ausfiltern (erwarteter Dialog). Nicht gegen eine laufende Instanz geprüft.
4. Weitere Leitfragen aus Konzept Abschnitt 2 als gespeicherte Ansichten (z. B. `list_sort_changed` nach `sort_key`).
5. Zugriff auf das Dashboard auf Super-Admins/Max beschränken.

Dieser Ablauf ist **nicht** gegen eine laufende Instanz geprüft.

## 6. Offene Schritte vor der Aktivierung

- Umami auf dem VPS bereitstellen und hinter Caddy routen (AT-266).
- `VITE_ANALYTICS_*` als Repository-Variablen setzen und im Deploy-Workflow in `App/Frontend/.env` schreiben (Laufzeit-Konfiguration, kein neuer Build nötig).
- Datenschutzerklärung, `LegalFooter`-Hinweis und AV-Vertrag um "Nutzungsanalyse" ergänzen (E8).
- Entscheidungen E1 bis E9 im Konzept von Max bestätigen lassen.
