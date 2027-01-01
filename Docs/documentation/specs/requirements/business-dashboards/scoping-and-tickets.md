# Zuschnitt, Ticketvorschläge, offene Fragen

Bezug: [org-admin-questions.md](org-admin-questions.md) (O1-O12),
[platform-questions.md](platform-questions.md) (P1-P11).

## 4. Zuschnitt

### Optionen

| Option | Wer sieht es | Technik heute | Stärken | Schwächen |
| --- | --- | --- | --- | --- |
| A Org-Dashboard erweitern | Org-Admin | `GET /api/dashboard/stats`, org-scoped Session, live | Daten liegen im Org-Schema, Rechte klar, Muster vorhanden | Antwort wächst; je Block evtl. eigener Endpunkt nötig |
| B Plattform-Panels erweitern | Super-Admin | `/api/admin/organizations/*-stats`, `usage_events`, `get_org_engine` je Org | live, im Produkt, kein neuer Dienst | Last wächst mit Org-Zahl; keine Historie über 12 Monate |
| C metrics-Endpunkt (#1083) | Sammler, Vault-Notiz | geplant, schreibgeschützt, Wochen-Zählwerte je Org ohne PII | entkoppelt, Zeitreihen über Wochen, Alarme möglich | Token-Konzept und Datenschutz-Review vor Umsetzung (#1083); nicht für Org-Admins |
| D Grafana (#824) | Betreiber | nicht vorhanden | freie Exploration, Alarme, viele Zeitreihen | eigener Dienst; laut #935 erst bei ≥ 2 Kriterien |

### Prüfung der Grafana-Kriterien aus #935

| Kriterium | Stand für Business-Signale |
| --- | --- |
| mehr als 10 Zeitreihen | möglich: P3/P7/P9 je Org × Typ ergeben schnell > 10 Reihen; bei heutiger Org-Zahl unbestätigt |
| Alarme mit Schwellen | für Business-Fragen nicht belegt; Abfluss-Schwelle für Exporte ist ein Security-Fall (#935, R11) |
| zweiter Betrachter | unbestätigt |
| freie Exploration | unbestätigt; die Fragen oben sind feste Kennzahlen |

Ergebnis: höchstens ein Kriterium ist belegbar, Grafana ist für Business-Dashboards **nicht**
begründet. Neu prüfen, wenn F11 zwei Kriterien bestätigt.

### Empfehlung

1. **Alle Org-Fragen (O1-O12) in Option A.** Sie brauchen Org-Schema-Daten und gehören dem
   Org-Admin. Nicht alles in `GET /api/dashboard/stats` packen, sondern je Block einen Endpunkt
   unter `/api/dashboard/` (z. B. `progress`, `year-comparison`), damit Ladezeit und Tests klein
   bleiben. Endpunktnamen unbestätigt.
2. **Betreiber-Fragen aus `usage_events` und Shared-Schema (P1, P2, P3, P8, P9, P10) in Option B.**
   Schnell, kein neuer Dienst, gleiche Rechte wie heute.
3. **Betreiber-Fragen mit Schleife über alle Org-Schemas (P4, P5, P6-Claims, P11) zuerst in B**,
   mit Messung der Antwortzeit; ab Schwelle F10 auf Vorberechnung oder Option C umstellen.
4. **Option C (#1083) für Zeitreihen über Wochen und für den Audit-Sammler** (Abschnitt
   `business`, heute `not_collected`). Inhalt: Wochenzählwerte aus `usage_events` und, nach F5,
   Exporte. Keine Org-Schema-Abfragen im metrics-Endpunkt, damit er ohne Org-Zeilenzugriff
   auskommt.
   **Stand:** `GET /api/admin/metrics/organizations` liefert Wochenzählwerte aus `usage_events` für
   die Super-Admin-Seite „Kennzahlen“. Weitere Kennzahlen kommen als eigener Endpunkt unter
   `/api/admin/metrics` und eigener Abschnitt der Seite dazu. Exporte sind enthalten (F5). Offen: der Zugriff
   für Sammler (Token-Konzept); bis dahin nur mit Super-Admin-Anmeldung.
5. **Option D zurückstellen** (siehe Kriterien).

## 5. Ticketvorschläge

Noch nicht angelegt. Reihenfolge = Vorschlag zur Priorität.

1. **Org-Dashboard: KPI-Zeile für das laufende Jahr (O1, O2, O3).** Neue Karten für Preise,
   Stückzahl, Sachwert, ausgeloste Preise und Auslieferungsquote, alle per `COUNT`/`SUM` im
   Org-Schema. Klärt nebenbei, ob die Erfüllungsquote nach Zeilen oder Stück zählt (F4).
2. **Org-Dashboard: offene Auslieferungen je Türchen-Tag (O4).** Gestapeltes Balkendiagramm
   Tag 1-24 × Status mit den vorhandenen Statusfarben. Nutzt nur `draw_assignments`, keine Migration.
3. **Org-Dashboard: Jahres-Checkliste „offene Aufgaben“ (O5).** Karte mit den acht Schritten aus
   vorhandenen Daten, jeder Schritt verlinkt auf den zuständigen Tab. Echte Fristen kommen erst
   nach F3.
4. **Super-Admin: Auslosungen je Monat und Org-Zustände anzeigen (P1, P2).** `draws_per_month`
   wird schon geliefert, aber nicht gezeigt; dazu Zählwerte angelegt/aktiv/Soft-Delete/Demo.
   Demo-Behandlung nach F1.
5. **Super-Admin: Nutzung und Phase je Org in der Org-Liste (P3, P4, P5).** Neue Spalten in der
   `OrganizationList` (EntityList) für letzte Aktivität, Ereignisse, Phase und Jahreswerte.
   Antwortzeit messen, Schwelle nach F10.
6. **Org-Dashboard: Jahresvergleich (O6, O7, O8).** Read-only Tabelle Jahr × Kennzahl inkl.
   Spender neu/wiederkehrend und Gewinnnummern-Zuordnung. Darstellung nach F7 (EntityList oder
   dokumentierte Ausnahme).
7. **Usage-Event `export.created` für Business-Zählwerte (P7).** Neben der Logzeile ein
   personenfreies `usage_events`-Ereignis (Org, Jahr). Umgesetzt nach F5; ändert keine Tabelle.
8. **Präzisierung #1083: Inhalt des metrics-Endpunkts.** Kennzahlenliste aus Abschnitt 4
   Empfehlung 4 als Vertrag festlegen. Kein neues Ticket, sondern Kommentar oder Akzeptanzkriterium
   an #1083.
9. **Klärung Datenmodell Spendeneingang und Fristen (O10, O11, F2, F3).** Fachkonzept, ob Zusage
   und Eingang von Preisen sowie Fristen je Jahr erfasst werden sollen. Erst danach
   Migrations-Tickets.

## 6. Fragen an den Maintainer

| ID | Frage | betrifft |
| --- | --- | --- |
| F1 | Demo-Orgs (`is_demo`) aus Plattform-Kennzahlen ausblenden, getrennt zeigen oder mitzählen? | P1-P3, P9 |
| F2 | Was ist mit „Steuerberichten“ gemeint: die Ordnungsamt-Listen vorher/nachher, ein künftiger Steuer-Export oder Spendenbescheinigungen? | O10 |
| F3 | Gibt es feste Fristen je Jahr (Ordnungsamt, Auslieferung, Abholung), die erfasst werden sollen? Heute gibt es kein Termin-Modell. | O5, Ticket 9 |
| F4 | Auslieferungsquote nach Zeilen oder nach Stück (`quantity`); Zuteilungen ohne Gewinner im Nenner? | O3, Ticket 1 |
| F5 (entschieden 2026-12-29: Usage-Event) | Exportzählwerte per zusätzlichem Usage-Event (klein) oder nur über die Logpipeline (#935)? | P7, Ticket 7 |
| F6 (Schwelle 5 entschieden 2026-12-09; Org-Liste bleibt exakt; Nenner-Schwelle 20 weiter offen) | Mindestgruppengröße für kundenbezogene Zählwerte je Org im Super-Admin-Bereich: 5 als Vorschlag ok? Gilt sie auch für die vorhandene Spalte `customer_count` der Org-Liste? Nenner-Schwelle 20 für `cross_org_customer_rate` ok? | P5, P6 |
| F7 | Read-only Aggregat-Tabellen (Jahresvergleich): als `EntityList` oder als dokumentierte Ausnahme in AGENTS.md §2? | O8, Ticket 6 |
| F8 | Spender-Ranglisten mit Namen: gar nicht, nur im Export oder im Dashboard? | O6 |
| F9 | Org-Liste im Super-Admin: Werte über alle Jahre behalten, auf laufendes Jahr umstellen oder beides? | P5 |
| F10 | Ab welcher Antwortzeit oder Org-Zahl sollen Per-Org-Schleifen vorberechnet werden? | P4, P5, P11 |
| F11 | Gibt es einen zweiten Betrachter oder Bedarf an freier Exploration (Grafana-Kriterien)? | Option D |
| F12 | Werden Spendenzusagen vor Eingang heute außerhalb der App geführt, und soll die App das abbilden? | O11 |
| F13 | Ist die vorgeschlagene Priorität (Fortschritt des laufenden Jahres vor Jahresvergleich vor Plattform-Details) richtig? | alle |
