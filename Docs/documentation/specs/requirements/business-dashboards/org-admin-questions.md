# Kandidatenfragen: Org-Admin

Ort: Org-Dashboard (`DashboardScreen`), Session über `get_current_org_session()`, Zugriff
`@admin_required`. Jahr = `currentYear` aus dem Year-Context. Fundstellen und Kürzel siehe
[current-state.md](current-state.md); Legende und Datenschutzregeln siehe [README.md](README.md).

Datenschutz für alle Org-Fragen: nur Aggregate der eigenen Org; keine Namen, Gewinnnummern oder
Adressen im Dashboard-Response. Mindestgruppengröße nicht nötig (Admin sieht die Zeilen ohnehin
in den Listen), Ausnahmen sind in der Zeile vermerkt.

## Übersicht

| ID | Frage | Quelle (Status) | Aggregation, Zeitraum | Datenschutz | Aufwand | Prio |
| --- | --- | --- | --- | --- | --- | --- |
| O1 | Wie viele Preise (Positionen, Stück) mit welchem Sachwert sind für dieses Jahr erfasst? | `items` (vorhanden); Logik analog `organization_stats_service.py:43-51`, dort aber ohne Jahresfilter | `COUNT`, `SUM(quantity)`, `SUM(unit_price*quantity)`, `WHERE year=:y` | Aggregat eigene Org | S | P1 |
| O2 | Wie viele Preise sind ausgelost, wie viele blieben ohne Gewinner? | `draw_result.total_items/total_assigned`, `draw_assignments.winning_number IS NULL` (vorhanden) | Summen je Jahr; Stand der letzten Auslosung | Aggregat, keine Gewinnnummern | S | P1 |
| O3 | Wie hoch ist die Auslieferungsquote? | `draw_assignments.status` (teilweise: Chart existiert, zählt Zeilen) | `SUM(quantity)` je Status / Gesamt, Jahr | Aggregat | S | P1 |
| O4 | An welchen Türchen-Tagen sind noch Preise offen oder problematisch? | `draw_assignments.draw_date`, `status` (vorhanden) | `COUNT`/`SUM(quantity)` je `draw_date` × Status, Jahr | Aggregat je Tag, keine Gewinnnummern | S | P1 |
| O5 | Welche offenen Aufgaben hat dieses Jahr (Checkliste)? | abgeleitet aus `year_metadata`, `delivery_methods`, `items`, `winning_number`, `draw_result`, `draw_assignments`, `pending_*` (teilweise) | je Schritt Ja/Nein bzw. Anzahl offen, Jahr | nur Ja/Nein, Anzahlen, Datum; keine Personen | M | P1 |
| O6 | Wie viele Spender beteiligen sich dieses Jahr, wie viele sind neu oder wiederkehrend? | `items.donator_id` + `items.year` (vorhanden) | `COUNT(DISTINCT donator_id)` je Jahr; neu = nicht im Vorjahr | Anzahlen, keine Spendernamen (F8) | M | P2 |
| O7 | Wie viele Gewinnnummern sind angelegt und wie viele davon einem Kunden zugeordnet? | `winning_number.year/customer_id`, `year_metadata.highest_ticket_number` (vorhanden) | `COUNT`, `COUNT(customer_id)`, Quote zu `highest_ticket_number`, Jahr | Anzahlen, keine Nummern oder Secrets | S | P2 |
| O8 | Jahresvergleich: Preise, Sachwert, Spender, Gewinnnummern, Auslieferungsquote | wie O1, O3, O6, O7 je Jahr (vorhanden) | gleiche Kennzahlen `GROUP BY year`, alle Jahre der Org | Aggregat je Jahr | M | P2 |
| O9 | Wie viele Kunden nutzen die PWA, und wie entwickelt sich das über die Saison? | `customer.portal_account_id` (vorhanden, Karte existiert); Verlauf über `customer_account_org_link.first_claimed_at` (vorhanden, Shared-Schema) | Anteil; Claims je Woche, Saison des Jahres | Anzahlen; Shared-Schema strikt auf eigene Org filtern | M | P3 |
| O10 | Ist die Dokumentation fürs Ordnungsamt/Finanzamt vollständig? | Steuer-Export fehlt; Ordnungsamt-Exporte vorhanden, Erzeugung als Log und Zählwert ohne Exporttyp (`export.created`) → Erzeugt-Status fehlt | abgeleitet: Bereitschaft (Auslosung da, alle Zuteilungen `verteilt`); ohne DB-Spur kein „wurde erstellt“ | Status ohne Inhalt der Exporte | M (Ableitung) / L (Spur) | P2, unbestätigt |
| O11 | Wie viele Spendenzusagen sind noch nicht eingegangen? | fehlt: kein Zusage-/Eingangsfeld an `items`/`donators` | `COUNT`/`SUM` nach Eingangsstatus, Jahr | Aggregat | L | P3, unbestätigt |
| O12 | Wie viele Benachrichtigungen (Gewinn, Türchen) wurden verschickt? | `notification_log` (vorhanden); Bezug zur Org über deren Schema | `COUNT` je `notification_type` und Tag, Jahr über `notified_date` | Anzahlen, keine Empfänger | S | P3 |

## Visualisierung je Frage

Muster aus dem Bestand: antd `Card` + `Statistic` (wie `PendingRequestsCard`), recharts
`BarChart` in `Card` mit `chartStyles.ts` und festen Statusfarben (wie `FulfillmentBreakdownChart`).
Layout `Row/Col` mit `xs={24} lg={12}` wie `DashboardScreen.tsx:84-99`.

| ID | Darstellung |
| --- | --- |
| O1 | KPI-Zeile aus drei `Statistic`-Karten (Positionen, Stück, Sachwert in Org-Währung `organizations.currency`) |
| O2 | `Statistic` „ausgelost / gesamt“ plus `Progress`; Hinweis, wenn noch keine Auslosung existiert |
| O3 | `Statistic` mit Prozent; vorhandenes `FulfillmentBreakdownChart` auf Stückzahl umstellen oder beides zeigen (Frage F4) |
| O4 | gestapeltes `BarChart`, x = Tag 1-24, Stapel = `offen/verteilt/problem` in den vorhandenen Statusfarben |
| O5 | Karte mit Checkliste (antd `Steps` oder `List` ohne Zeilendaten); jeder Punkt verlinkt auf den zuständigen Tab |
| O6 | zwei `Statistic` (gesamt, davon neu); im Jahresvergleich als Spalte |
| O7 | `Statistic` „zugeordnet / angelegt“ und Quote zu `highest_ticket_number` |
| O8 | read-only Tabelle Jahr × Kennzahl, optional `BarChart` je Kennzahl; EntityList-Frage siehe F7 |
| O9 | vorhandene `RegistrationBreakdownChart` plus Linien-/Balkendiagramm „Claims je Woche“ |
| O10 | Ampel-Karte je Export (`ordnungsamt_vorher`, `ordnungsamt_nacher`, später Steuer) |
| O11 | erst nach Datenmodell-Entscheidung; dann `Statistic` + Liste nach Status |
| O12 | kleines `BarChart` je Tag oder zwei `Statistic` |

## Anmerkungen je Frage

- **O1**: Sachwert nutzt `unit_price` (Pflichtfeld, `>= 0`, `item_model.py:56`, `:81`).
  Ob `unit_price` der steuerlich relevante Wert ist, ist unbestätigt.
- **O2**: `total_items` ist die Zahl der Preis-Positionen (`len(items)`), `total_assigned` die
  Zahl der Zuteilungszeilen (`BE/tombola/draw/domain/draw_service.py:57-61`), beides keine
  Stückzahlen. Für eine Stück-Kennzahl `SUM(draw_assignments.quantity)` nutzen.
  `draw_result` kann je Jahr neu geschrieben werden (`force`, `draw_routes.py:47-50`).
  Die Kennzahl zeigt immer den Stand der aktuellen Auslosung; Historie verworfener Läufe gibt es nicht.
- **O3**: Heute zählt das Dashboard Zuteilungszeilen (`org_analytics_service.py:48-52`). Eine
  Zeile kann `quantity > 1` haben (`draw_assignment_model.py:76-78`), Stückquote und Zeilenquote
  weichen dann ab. Zuteilungen ohne Gewinner (`winning_number IS NULL`) gehören nicht in den Nenner
  (unbestätigt, F4).
- **O4**: Kein Zeitstempel für den Statuswechsel, deshalb nur Bestand, keine Durchlaufzeit
  („wie lange bis zur Auslieferung“ wäre L: neue Spalte).
- **O5**: Vorschlag für die Schritte, alle aus vorhandenen Daten (Reihenfolge unbestätigt):
  1. Jahreskonfiguration angelegt (`year_metadata` für das Jahr),
  2. Lieferarten konfiguriert (`delivery_methods` für das Jahr),
  3. Preise erfasst (O1 > 0),
  4. Gewinnnummern angelegt (O7 > 0),
  5. Auslosung durchgeführt (`draw_result` für das Jahr),
  6. Auslieferungen offen/Problem (O4),
  7. offene Änderungs- und Kontaktanfragen (vorhanden, `org_analytics_service.py:60-65`),
  8. PII-Löschung nach Auslosung fällig ab Datum (aus `pii_retention_service.py:42-46`;
     Datum, keine Personen).
  Echte Fristen (z. B. Abgabe beim Ordnungsamt) fehlen im Datenmodell (F3).
- **O6**: Keine Top-Spender-Rangliste mit Namen im Dashboard; „Spender-Analyse: wer hat welchen
  Wert gespendet“ (`business-requirements.md`, Phase 3) gehört in einen Export oder in die
  Spenderliste, nicht ins Aggregat-Dashboard (F8).
- **O7**: `customer_id IS NULL` heißt Blanko-Los für den Druck (`winning_number_model.py`
  Docstring, HAP-25), nicht „unverkauft“. Verkaufszahlen sind ohne neues Feld nicht ableitbar.
- **O9**: `first_claimed_at` liegt im Shared-Schema; die Abfrage muss strikt auf
  `organization_id` der eigenen Org filtern.
- **O10/O11**: siehe [scoping-and-tickets.md](scoping-and-tickets.md), Fragen F2 und F5.
