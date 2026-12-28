# Ist-Stand: vorhandene Dashboards und Datenlage

> **Hinweis (2026-12-09):** Dieser Stand (Basis `origin/dev` b09b5042) ist in Teilen überholt,
> durch #1101, #1103 und #1107:
>
> - **Erfüllung und Lieferart** (Abschnitt 1): gezählt werden nicht mehr Zuteilungszeilen
>   (`COUNT(*)`), sondern Stück (`SUM(quantity)`) der Zuteilungen mit Gewinner der jeweils
>   neuesten `DrawResult` je Jahr (#1107).
> - **Jahresfilter:** Für Erfüllung und Lieferart gilt nicht mehr `draw_date`, sondern
>   `DrawResult.year` (#1107). Offene Änderungsanfragen zählen nur noch an den Zuteilungen der
>   neuesten `DrawResult` je Jahr, nicht mehr über `draw_date`; Anfragen ersetzter Auslosungen
>   zählen nicht (#1108, Entscheidung 2026-12-09).
> - **Komponenten und Lücke:** Die Jahres-KPI-Zeile (#1101) zeigt Preise, Stückzahl, Sachwert und
>   Auslieferungsquote; das Diagramm „Auslieferungen je Türchen-Tag“ (#1103) ist neu. Die Lücke bei
>   Preisen, Sachwert und Auslosungsfortschritt entfällt damit.
> - Die Zeilenangaben zu `org_analytics_service.py` sind nicht mehr aktuell.
> - Zusätzlich durch #1104 überholt (Abschnitte 2 und 3): `draws_per_month` wird jetzt in einem
>   Panel angezeigt, und die Plattform- und Nutzungsauswertungen trennen Demo-Vereine über
>   `is_demo` ab. Der übrige Text wurde für diesen Hinweis nicht neu geprüft.

Geprüft auf `origin/dev` (b09b5042), 2026-12-09. Pfad-Kürzel:
`BE` = `App/Backend/app/features`, `ORG` = `BE/membership/organization`,
`FE` = `App/Frontend/src`. Zeilennummern je einzelner Datei per `grep -n` ermittelt.

## 1. Org-Dashboard (Org-Admin)

| Baustein | Fundstelle | Inhalt |
| --- | --- | --- |
| Route | `ORG/api/dashboard_routes.py:19-36` | `GET /api/dashboard/stats?year=`, `@admin_required` (`:31`), org-scoped Session |
| Registrierung | `App/Backend/app/core/config/app_factory_helpers.py:175` | Namespace unter `/api/dashboard` |
| Service | `ORG/domain/org_analytics_service.py:16-73` | `OrgAnalyticsService.get_dashboard_stats` |
| PWA vs. Papier | `org_analytics_service.py:37-42` | `COUNT(customer)` nach `portal_account_id` gesetzt/leer; **nicht** jahresbezogen |
| Jahresfilter | `org_analytics_service.py:44-46` | Filter über `extract(year, DrawAssignment.draw_date)`, nicht über `DrawResult.year` |
| Erfüllung | `org_analytics_service.py:48-52` | `COUNT(*)` je `DrawAssignment.status`; zählt **Zuteilungszeilen**, nicht `SUM(quantity)` |
| Lieferart | `org_analytics_service.py:54-58` | `COUNT(*)` je `delivery_method` |
| Offene Anfragen | `org_analytics_service.py:60-65` | Änderungsanfragen (jahresbezogen) und Kontaktänderungen (org-weit) |
| Screen | `FE/screens/DashboardScreen/DashboardScreen.tsx:40`, `:84-99` | lädt mit `currentYear`, vier Karten in `Row/Col` |
| Sichtbarkeit | `FE/App/tabItems.tsx:135-147` | Tab nur für `userRole === 'admin'` |
| Komponenten | `FE/screens/DashboardScreen/components/*` | `PendingRequestsCard` (antd `Statistic`), `RegistrationBreakdownChart`, `FulfillmentBreakdownChart`, `DeliveryMethodBreakdownChart` (recharts `BarChart` in antd `Card`) |
| Farbregel | `FulfillmentBreakdownChart.tsx:40-44` | feste Statusfarben `offen/verteilt/problem` |

Lücke: keine Kennzahl zu Preisen, Sachwert, Spendern, Gewinnnummern, Auslosungsfortschritt,
Jahresvergleich oder Dokumentationsstand.

## 2. Super-Admin-Plattform (Betreiber)

| Baustein | Fundstelle | Inhalt |
| --- | --- | --- |
| Org-Liste mit Stats | `ORG/api/routes.py:51-63`, `ORG/domain/organization_stats_service.py:27-64` | je Org live: Benutzer, Preise, Stückzahl, Spender, Kunden, Sachwert, Jahre; **über alle Jahre** |
| Spalten | `FE/screens/SuperAdminScreen/components/OrganizationList/hooks/useOrganizationTableColumns/useOrganizationTableColumns.tsx:82-113` | `EntityList`-Spalten aus `stats`, darunter `customer_count` (`:109-113`) als exakter Wert je Org, ohne Mindestgruppengröße |
| Plattform-Stats | `ORG/api/routes.py:98-108`, `ORG/domain/platform_analytics_service.py:35-84` | Kundenkonten gesamt, Cross-Org-Quote, Push-Abos |
| Org-Schleife | `platform_analytics_service.py:52-73` | eine Verbindung je aktiver Org pro Request; nur `deleted_at IS NULL`, **kein** `is_demo`-Filter |
| Nutzungs-Stats | `ORG/api/routes.py:111-121`, `ORG/domain/usage_event_service.py:59-100` | aktive Orgs, Ereignisse je Typ, Auslosungen je Monat (12 Monate) |
| Panels | `FE/screens/SuperAdminScreen/components/PlatformStatsPanel/PlatformStatsPanel.tsx:54-80`, `UsageStatsPanel/UsageStatsPanel.tsx:63-115` | antd `Statistic`-Karten |
| Ungenutzte Daten | `FE/shared/types/organization.ts:50-53` | `draws_per_month` wird geliefert und typisiert, aber in keinem Panel angezeigt |

## 3. Nutzungsereignisse (`usage_events`)

- Modell `ORG/domain/usage_event_model.py:32-39`, Shared-Schema, Felder `event_type`, `org_id`, `year`.
- Typen `usage_event_service.py:26-30`: `draw.started`, `item.created`, `donator.created`,
  `customer.created`, `auth.login`. Aufrufer: `BE/tombola/draw/api/draw_routes.py:51`,
  `BE/tombola/item/api/item_routes.py:112`, `BE/membership/donator/api/routes.py:90`,
  `BE/membership/customer/api/routes.py:120`, `BE/membership/auth/api/routes.py:117`.
- Kein `is_demo`-Filter in der Aggregation (`usage_event_service.py:70-88`).
- `export.created` (#1084) ist **kein** Usage-Event, sondern nur eine Logzeile
  (`BE/tombola/export/domain/export_audit.py:146`, Konstante
  `App/Backend/app/core/config/constants.py:160`). Exportzählwerte sind heute nur über die
  Logpipeline (#935) auswertbar, nicht per SQL.

## 4. Datenlage im Domänenmodell

| Fachobjekt | Tabelle / Fundstelle | Für Kennzahlen nutzbare Felder | Lücken |
| --- | --- | --- | --- |
| Preis | `items`, `BE/tombola/item/domain/item_model.py:44-61` | `year`, `quantity`, `unit_price`, `donator_id`, `raffle_start_day/end_day`, `created_at` | keine Kategorie, kein Eingangs-/Zusagestatus |
| Spender | `donators`, `BE/membership/donator/domain/models.py:36-57` | Anzahl, Bezug über `items.donator_id`, `created_at` | kein Jahresbezug außer über Preise; kein Zusage-/Eingangsdatum |
| Gewinnnummer | `winning_number`, `BE/membership/customer/domain/winning_number_model.py:49-61` | `year`, `customer_id` (NULL = Blanko-Los für Druck, HAP-25) | kein Verkauft-Status; „verkauft“ nicht ableitbar |
| Jahr | `year_metadata`, `BE/tombola/year/domain/year_metadata_model.py:28-34` | `highest_ticket_number`, `max_double/triple_winners` | keine Termine/Fristen |
| Lieferarten | `delivery_methods`, `BE/tombola/year/domain/delivery_method_model.py:23-35` | je Jahr konfiguriert | - |
| Auslosung | `draw_result`, `BE/tombola/draw/domain/draw_model.py:33-51` | `year`, `draw_at`, `total_items`, `total_assigned` | Neu-Auslosung per `force` (`draw_routes.py:47-50`) |
| Zuteilung | `draw_assignments`, `BE/tombola/draw/domain/draw_assignment_model.py:41-123` | `draw_date`, `winning_number` (NULL = ohne Gewinner), `quantity`, `status` (`:84-89`), `delivery_method`, `pending_change_request` | kein Zeitstempel für Statuswechsel, nur `created_at` → keine Durchlaufzeit |
| Kunde | `customer`, `BE/membership/customer/domain/models.py:58-75` | `portal_account_id`, `pending_contact_change`, `preferred_delivery_method` | kein Jahresbezug |
| PWA-Konto | `customer_account`, `customer_account_org_link` (`BE/membership/customer_account/domain/models.py:40`, `:121-143`) | `first_claimed_at` je Org | - |
| Benachrichtigung | `notification_log`, `BE/tombola/draw/domain/notification_log_model.py:31-43` | `notified_date`, `notification_type` (`win`, `door_open`) | - |
| Organisation | `organizations`, `ORG/domain/organization_model.py:50-98` | `created_at`, `deleted_at`, `is_demo`, `pwa_enabled`, Aufbewahrungsmonate | - |
| Benutzer | `user`, `BE/membership/auth/domain/user_model.py:29-49` | `organization_id`, `role`, `is_active`, `last_login` | - |
| Exporte | nur Log `export.created` | Typ, Umfang, Jahr | keine DB-Spur |

**Steuer-Dokumentation**: Es gibt keinen Steuer-Export im Code; `business-requirements.md` führt
ihn als ⏳. Vorhanden sind die Ordnungsamt-Listen `ordnungsamt_vorher` und `ordnungsamt_nacher`
(`BE/tombola/export/domain/services.py:153-155`, `:174-183`). Ob „Steuerberichte“ diese Listen
meint, ist **unbestätigt** (Frage F2).

**Fristen**: Es gibt kein Termin- oder Aufgabenmodell. Belegte zeitliche Regeln sind die
PII-Aufbewahrung nach Auslosung (`BE/tombola/draw/domain/pii_retention_service.py:31-46`) und
die Aufbewahrungsmonate je Org (`organization_model.py:93-98`).
