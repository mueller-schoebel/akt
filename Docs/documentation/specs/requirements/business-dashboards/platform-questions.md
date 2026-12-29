# Kandidatenfragen: Super-Admin / Betreiber

Ort heute: `SuperAdminScreen` mit `PlatformStatsPanel`, `UsageStatsPanel` und der
`OrganizationList` (`EntityList`). Zugriff `@super_admin_required`. Fundstellen siehe
[current-state.md](current-state.md), Legende und Datenschutzregeln siehe [README.md](README.md).

Datenschutz für alle Plattform-Fragen: Der Betreiber darf keine Zeilendaten einer Org sehen
(`specs/platform/auth/super-admin-dashboard.md` §1). Ausgabe nur als Zählwert je Org oder
plattformweit. Kundenbezogene Zählwerte je Org unter 5 als `<5` (Schwelle F6). Org-Namen sind
Betreiberdaten (Mandanten), keine PII der Tombola-Teilnehmer.

## Übersicht

| ID | Frage | Quelle (Status) | Aggregation, Zeitraum | Datenschutz | Aufwand | Prio |
| --- | --- | --- | --- | --- | --- | --- |
| P1 | Wie viele Orgs sind angelegt, aktiv, im Soft-Delete, Demo? | `organizations.created_at/deleted_at/is_demo` + `usage_events` (teilweise: „aktive Orgs“ vorhanden, ohne Demo-Filter) | `COUNT` je Zustand; aktiv = Ereignis in 12 Monaten | Org-Zählwerte, keine Teilnehmer-PII | S | P1 |
| P2 | Wie viele Auslosungen laufen je Monat? | `usage_events` `draw.started` (vorhanden, Backend liefert `draws_per_month`, Anzeige fehlt) | `COUNT` je Monat, 12 Monate | Zählwerte | S | P1 |
| P3 | Welche Org nutzt die Anwendung wie stark (letzte Aktivität, Ereignisse je Typ)? | `usage_events.org_id/event_type/created_at` (umgesetzt: Seite „Kennzahlen“, 12 Wochen) | `MAX(created_at)`, `COUNT` je Org × Typ, 12 Monate | Logins nur Monat/Klasse (README Regel 4) | M | P1 |
| P4 | In welcher Phase steht jede Org im laufenden Jahr? | abgeleitet je Org-Schema: `items`, `winning_number`, `draw_result`, `draw_assignments` (vorhanden) | je Org Phase 0-4 (siehe Anmerkung), Jahr | Phase je Org, keine Zeilen | M | P1 |
| P5 | Wie groß ist jede Org im laufenden Jahr (Preise, Sachwert, Spender, Kunden)? | `organization_stats_service.py:27-64` (teilweise: nur über alle Jahre) | wie heute, zusätzlich `WHERE year=:y` | Kunden je Org `<5` (F6) | S | P2 |
| P6 | Wie stark wird die PWA genutzt (Orgs mit PWA, Konten, Claims je Woche)? | `organizations.pwa_enabled`, `customer_account`, `customer_account_org_link.first_claimed_at`, `push_subscription` (teilweise) | `COUNT`; Claims je Woche plattformweit und je Org (mit `<5`) | Claims je Org `<5`; Quote erst ab Nenner-Schwelle (F6) | M | P2 |
| P7 | Wie viele Exporte je Typ, Org und Woche entstehen? | `usage_events` `export.created` (umgesetzt: Seite „Kennzahlen“, Summe über alle Exporttypen) | `COUNT` je Org × Woche | nur Org/Woche/Jahr; Exporttyp nur im Log | M | P2 |
| P8 | Wie viele Admins sind je Org aktiv? | `user.organization_id/is_active/last_login` (vorhanden) | Klassen: Login in 30/90 Tagen; keine exakten Tageswerte | Klassen, keine Namen oder Zeitpunkte | S | P3 |
| P9 | Wie wächst der Datenbestand (Preise, Spender, Kunden je Woche)? | `usage_events` `item/donator/customer.created` (vorhanden) | `COUNT` je Woche × Typ, 12 Monate | Zählwerte je Woche | S | P3 |
| P10 | Welche Orgs werden bald endgültig gelöscht, welche Aufbewahrung ist eingestellt? | `organizations.deleted_at`, `customer/donor_retention_months` (vorhanden) | `COUNT` je Monat bis Hard-Delete; Verteilung der Aufbewahrungsmonate | Betreiberdaten | S | P3 |
| P11 | Wie viele Push-Benachrichtigungen gehen je Tag raus? | `notification_log` je Org-Schema (vorhanden) | `COUNT` je Tag × Typ, Summe über Orgs, Saison | Summen, keine Empfänger | M | P3 |

## Visualisierung je Frage

Muster: `Statistic`-Karten wie `PlatformStatsPanel`/`UsageStatsPanel`, Per-Org-Werte als
zusätzliche Spalten der vorhandenen `OrganizationList` (`EntityList`, Spalten-Hook
`useOrganizationTableColumns`), Zeitreihen als recharts `BarChart` mit `chartStyles.ts`.

| ID | Darstellung |
| --- | --- |
| P1 | `Statistic`-Zeile (angelegt, aktiv, Soft-Delete, Demo) im `UsageStatsPanel` |
| P2 | `BarChart` 12 Monate aus vorhandenem `draws_per_month` |
| P3 | umgesetzt als eigene Seite „Kennzahlen“ (`MetricsPage`): Summe je Typ, Wochen als `expandable` |
| P4 | Spalte „Phase“ als antd `Tag` in `OrganizationList`, plus `Statistic` „Orgs je Phase“ |
| P5 | vorhandene Spalten auf Jahresauswahl umstellen oder Spalten „lfd. Jahr“ ergänzen (F9) |
| P6 | `Statistic`-Karten im `PlatformStatsPanel` plus `BarChart` Claims je Woche |
| P7 | umgesetzt als Spalte „Exporte“ der Seite „Kennzahlen“, wie P3 |
| P8 | Spalte „aktive Admins (90 Tage)“ in `OrganizationList` |
| P9 | `BarChart` je Woche, drei Serien |
| P10 | `Statistic` „Hard-Delete in 30 Tagen“; Aufbewahrung als kleine Verteilung |
| P11 | `BarChart` je Tag in der Saison |

## Anmerkungen je Frage

- **P1/P2/P3/P9**: Demo-Orgs (`is_demo`) fließen heute in alle Nutzungszahlen ein
  (`usage_event_service.py:70-88` filtert nicht). Ob sie ausgeblendet oder getrennt gezeigt
  werden, ist F1.
- **P3**: Login-Ereignisse je Org nur als Monatswert oder Klasse zeigen (README, Regel 4), weil
  hinter einer Org oft eine einzelne Person steht.
  Umgesetzt in `org_metrics_service.py`: Login-Klasse über 30 Tage, letzte Aktion nur als Woche und
  ohne Logins; neue Kunden je Woche von 1 bis 4 werden zurückgehalten, ebenso die Summe, aus der sie
  sich ableiten ließen. Eine 0 wird als 0 gezeigt. Das Zurückhalten gilt nur für diese Ansicht
  (README, Regel 2).
- **P4**: Phasenvorschlag (unbestätigt): 0 = keine Preise im Jahr, 1 = Preise erfasst,
  2 = Gewinnnummern angelegt, 3 = ausgelost, 4 = alle Zuteilungen `verteilt`. Berechnung je Org
  über `get_org_engine` wie `organization_stats_service.py:41-54`.
- **P4/P5/P11 Last**: Jede dieser Kennzahlen öffnet eine Verbindung je Org pro Request, wie
  heute schon `platform_analytics_service.py:52-73` und die Org-Liste (`routes.py:63`). Bei
  wachsender Org-Zahl braucht es Caching oder eine Vorberechnung; die Spec von AT-151 schließt
  Vorberechnung bisher aus („No materialization job“). Schwelle siehe F10.
- **P6**: `cross_org_customer_rate` (`platform_analytics_service.py:75-78`) erst ab Nenner ≥ 20
  Konten anzeigen (README, Regel 2). Claims je Org und Woche unter 5 als `<5`.
- **P7**: Entschieden am 2026-12-29 (F5): Usage-Event `export.created` mit Org und Jahr, ohne
  Exporttyp und ohne Person, geschrieben in `export_audit.py` neben der Logzeile. Nicht gezählt
  werden die QR-Vorschau am Bildschirm und Exporte durch Super-Admins oder PWA-Konten (keine Org im
  Token). Gezählt wird erst seit Einführung; frühere Wochen stehen auf 0.
- **P8**: `last_login` wird je Benutzer gespeichert; der Response enthält nur Klassen je Org,
  nie Benutzernamen oder Zeitpunkte.
- **P10**: rein organisatorische Daten des Betreibers; keine Teilnehmer-PII.
