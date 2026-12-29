# Business-Dashboards: Spezifikation

Stand 2026-12-09, Ticket #1095 (verwandt #1083, #935, #824). Reine Spezifikation, kein Code.
Ziel: Kennzahlen entlang der Business-Aufgaben (Preise, Spender, Gewinnnummern, Auslosung,
Auslieferung, Dokumentation) für zwei Rollen festlegen und den Umsetzungsort pro Kennzahl wählen.

Die Fragenlisten sind **Kandidaten** zur Bestätigung durch den Maintainer, keine Entscheidung.

## Dateien

| Datei | Inhalt |
| --- | --- |
| [current-state.md](current-state.md) | (1) Ist-Stand der vorhandenen Dashboards mit Datei:Zeile, Datenlage im Domänenmodell |
| [org-admin-questions.md](org-admin-questions.md) | (2)+(3) Kandidatenfragen Org-Admin mit Quelle, Aggregation, Datenschutz, Aufwand, Priorität, Visualisierung |
| [platform-questions.md](platform-questions.md) | (2)+(3) Kandidatenfragen Super-Admin/Betreiber, gleiches Raster |
| [scoping-and-tickets.md](scoping-and-tickets.md) | (4) Zuschnitt, Empfehlung, (5) Ticketvorschläge, (6) Fragen an den Maintainer |

## Begriffe und Legende

- **Jahr = Event.** Es gibt kein eigenes Event-Modell; jede Tombola ist ein Jahr (`year`-Spalten,
  `year_metadata`). „Je Event“ heißt in diesem Dokument „je Jahr“.
- **Status „vorhanden“**: Spalte/Tabelle/Service existiert heute, die Kennzahl ist ohne Schemaänderung
  berechenbar. **„teilweise“**: Daten da, aber Endpunkt/Anzeige fehlt oder Semantik nicht eindeutig.
  **„fehlt“**: braucht neue Spalte, Tabelle oder Ereignis (Migration nur nach Absprache).
- **unbestätigt**: im Code nicht belegt, Annahme oder Fachfrage an den Maintainer.
- **Aufwand**: S = ein Service-Zweig + Karte, ohne Migration (≤ 1 Tag); M = neuer Endpunkt oder
  neues Diagramm, ggf. mehrere Services (2-3 Tage); L = Datenmodell/Migration oder neue Pipeline.
- **Priorität**: P1 = beantwortet die Kernfrage „wie weit sind wir in diesem Jahr“, P2 = Steuerung
  und Vergleich, P3 = nice to have.

## Datenschutz-Grundregeln

Gelten für alle Fragen; Abweichungen stehen in der jeweiligen Zeile.

1. **Nur Aggregate.** Jede Dashboard-Abfrage ist `COUNT`/`SUM`/`GROUP BY`; nie Zeilen-Listen,
   Namen, E-Mail, Adresse, Gewinnnummer oder `claim_secret`. So beschrieben in
   `specs/platform/auth/super-admin-dashboard.md` §1 und umgesetzt in
   `organization_stats_service.py:1-10` und `platform_analytics_service.py:1-12`.
2. **Rollenabhängige Mindestgruppengröße.**
   - *Org-Admin*: sieht die Zeilendaten der eigenen Org ohnehin in den Listen (Kunden, Spender,
     Zuteilungen). Kleingruppen-Unterdrückung bringt hier keinen Schutzgewinn; Aggregate reichen.
   - *Super-Admin*: darf keine Org-Zeilendaten sehen (DSGVO-Grenze laut Spec §1). Kundenbezogene
     Zählwerte je Org (Kunden, PWA-Konten, Claims) werden unter **5** als `<5` ausgegeben
     (Schwelle 5 bestätigt am 2026-12-09, siehe Frage F6; gilt für neue Auswertungen und alles,
     was nach außen gehen kann, die vorhandene Org-Liste bleibt exakt). Plattformweite Quoten mit kleinem Nenner
     (z. B. `cross_org_customer_rate`) erst ab Nenner ≥ 20 zeigen, sonst „zu wenig Daten“
     (Vorschlag, unbestätigt, F6). Umgesetzt ist die Schwelle nur auf der Seite „Kennzahlen“ und
     sie gilt auch nur dort: Org-Liste und Plattform-Summen zeigen weiter exakte Zahlen
     (bestätigt am 2026-12-29). UI-Texte dürfen deshalb keinen weitergehenden Schutz versprechen.
     Eine 0 darf als 0 erscheinen (bestätigt am 2026-12-29).
   - *metrics-Endpunkt / Grafana*: gleiche Regeln wie Super-Admin, zusätzlich nur Wochen-Buckets
     und keine IDs außer `org_id` (#1083).
3. **Nutzungsereignisse bleiben personenfrei.** `usage_events` speichert nur `event_type`,
   `org_id`, `year`, `created_at` (`usage_event_model.py:1-8`, `:32-39`), Aufbewahrung 12 Monate
   (`usage_event_service.py:24`). Neue Ereignisse dürfen dieses Schema nicht um Personenbezug erweitern.
4. **Login-Zählwerte grob halten.** Je Org gibt es oft nur ein bis zwei Admins; Login-Zahlen je
   Org und Tag würden das Verhalten einer Person zeigen. Daher Monats-Buckets oder Klassen
   (0, 1-5, 6-20, >20) statt exakter Tageswerte.

## Querverweise

- Signal-Architektur und Kriterien für Grafana: Issue #935, Katalog
  `Docs/documentation/ops/security/security-practices/detection/decision-template.md` Abschnitt (e).
- Audit-Sammler, Abschnitt `business` noch `not_collected`:
  `Docs/documentation/ops/release/audit-dashboard/audit-status-schema.md`.
- Fachliche Anforderungen (Dashboard, Spender-Analyse als 🔮 Phase 3):
  [business-requirements.md](../business-requirements.md).
