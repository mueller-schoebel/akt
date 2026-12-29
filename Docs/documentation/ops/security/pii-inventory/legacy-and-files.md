# PII-Inventar: Altlast-Tabellen in `public` und Quellen außerhalb von Tabellen

> **Status: Entwurf – rechtliche Einordnung (anonymisiert vs. pseudonymisiert) und Freigabe durch den Verantwortlichen stehen aus.** Ticket AT-259; Begriffe und Regelkürzel siehe [README](README.md).

## Altlast-Tabellen in `public` (D11)

Die Migrationen des Default-Binds legen in `public` weiterhin elf Tabellen an, die später nach `org_<uuid>` verschoben wurden und in keinem aktuellen Modell des Default-Binds mehr vorkommen: `blocks`, `customer`, `delivery_methods`, `donators`, `draw_assignments`, `draw_result`, `item_block_assignments`, `items`, `winning_number`, `year_metadata`, `year_context`. Auf einer frischen Datenbank sind sie leer. Ob die Produktionsdatenbank dort noch Zeilen hält, ist nicht aus dem Code ablesbar und muss vor dem ersten Lauf geprüft werden. Entschieden (D11, 2026-10-22): erst Produktion auf Inhalt prüfen (Mensch, lesende Abfrage), dann Migration (eigenes Ticket); bis dahin Abbruch, falls nicht leer. Bis dahin gilt die gleiche Regel wie die gleichnamige Spalte in `org_*`; Spalten ohne Gegenstück (`delivery_methods.year_id`, `year_context.*`) sind unkritisch. Die Inhaltsprüfung in Produktion steht noch aus.

| schema | table | column | type | null | category | rule | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| public | blocks | created_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | blocks | end_day | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | blocks | id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | blocks | name | VARCHAR(100) | nein | BIZ | KEEP | Altlast (D11): Blockname, administrativ |
| public | blocks | notes | TEXT | ja | FREETEXT | DUMMY_TEXT(len) | Altlast (D11): Freitext kann PII enthalten (D6/D13); nicht-NULL wird durch Platzhaltertext gleicher Längenklasse ersetzt, NULL bleibt NULL |
| public | blocks | start_day | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | blocks | updated_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | customer | city | VARCHAR(100) | ja | QUASI | DUMMY_CITY | Altlast (D11): Ortsname aus Wörterbuch, deterministisch via K (D4) |
| public | customer | created_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | customer | email | VARCHAR(255) | ja | DIRECT | PSEUDO(K,email) | Altlast (D11): `c-<hex12>@example.invalid`; gleiche Eingabe liefert gleiche Ausgabe über alle Tabellen (Konsistenz-Regel G2) |
| public | customer | first_name | VARCHAR(100) | nein | DIRECT | DUMMY_NAME(len) | Altlast (D11): Vorname; aus Wörterbuch, deterministisch via K, Längenklasse ±1 erhalten; NULL/leer bleibt |
| public | customer | id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | customer | last_name | VARCHAR(100) | nein | DIRECT | DUMMY_NAME(len) | Altlast (D11): Nachname; wie Vorname |
| public | customer | notes | TEXT | ja | FREETEXT | DUMMY_TEXT(len) | Altlast (D11): Freitext kann PII enthalten (D6/D13); nicht-NULL wird durch Platzhaltertext gleicher Längenklasse ersetzt, NULL bleibt NULL |
| public | customer | phone | VARCHAR(50) | ja | DIRECT | DUMMY_PHONE(len) | Altlast (D11): Fiktive Nummer aus reserviertem Bereich, Länge/Format-Klasse erhalten |
| public | customer | postal_code | VARCHAR(20) | ja | QUASI | GENERALIZE(plz,2) | Altlast (D11): Die ersten 2 Stellen bleiben (Verteilung), Rest via K (D4) |
| public | customer | street | VARCHAR(200) | ja | DIRECT | DUMMY_STREET(len) | Altlast (D11): Fiktiver Straßenname plus Hausnummer (Länge der Ziffernfolge erhalten) |
| public | customer | updated_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | delivery_methods | created_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | delivery_methods | id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | delivery_methods | is_default | BOOLEAN | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | delivery_methods | name | VARCHAR(100) | nein | BIZ | KEEP | Altlast (D11): Admin-konfigurierter Name |
| public | delivery_methods | year_id | INTEGER | nein | BIZ | KEEP | Entspricht dem Jahr (Altspalte) |
| public | donators | city | VARCHAR(100) | ja | QUASI | DUMMY_CITY | Altlast (D11): Ortsname aus Wörterbuch, deterministisch via K (D4) |
| public | donators | created_at | TIMESTAMP | ja | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | donators | email | VARCHAR(120) | ja | DIRECT | PSEUDO(K,email) | Altlast (D11): `d-<hex12>@example.invalid`; gleiche Eingabe liefert gleiche Ausgabe über alle Tabellen (Konsistenz-Regel G2) |
| public | donators | house_number | VARCHAR(20) | ja | QUASI | DUMMY_HOUSENO(len) | Altlast (D11): Zufällige Hausnummer gleicher Länge |
| public | donators | id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | donators | name | VARCHAR(100) | nein | DIRECT | DUMMY_ORG_NAME(len) | Altlast (D11): Spender kann Einzelperson oder Einzelunternehmer sein, daher stets ersetzt (D7) |
| public | donators | phone | VARCHAR(20) | ja | DIRECT | DUMMY_PHONE(len) | Altlast (D11): Fiktive Nummer aus reserviertem Bereich, Länge/Format-Klasse erhalten |
| public | donators | postal_code | VARCHAR(10) | ja | QUASI | GENERALIZE(plz,2) | Altlast (D11): Die ersten 2 Stellen bleiben (Verteilung), Rest via K (D4) |
| public | donators | street | VARCHAR(100) | ja | DIRECT | DUMMY_STREET(len) | Altlast (D11): Fiktiver Straßenname plus Hausnummer (Länge der Ziffernfolge erhalten) |
| public | donators | updated_at | TIMESTAMP | ja | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | draw_assignments | block_id | INTEGER | ja | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | draw_assignments | created_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | draw_assignments | delivery_method | VARCHAR(100) | nein | BIZ | KEEP | Altlast (D11): Name der Liefermethode |
| public | draw_assignments | draw_date | DATE | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | draw_assignments | draw_result_id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | draw_assignments | id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | draw_assignments | item_id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | draw_assignments | notes | TEXT | ja | FREETEXT | DUMMY_TEXT(len) | Altlast (D11): Freitext kann PII enthalten (D6/D13); nicht-NULL wird durch Platzhaltertext gleicher Längenklasse ersetzt, NULL bleibt NULL |
| public | draw_assignments | quantity | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | draw_assignments | status | VARCHAR(20) | nein | BIZ | KEEP | Altlast (D11): offen/verteilt/... |
| public | draw_assignments | winning_number | INTEGER | ja | BIZ | KEEP | Altlast (D11): Losnummer; Verknüpfung zum Kunden nur über winning_number |
| public | draw_result | created_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | draw_result | draw_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | draw_result | id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | draw_result | total_assigned | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | draw_result | total_items | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | draw_result | updated_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | draw_result | year | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | item_block_assignments | block_id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | item_block_assignments | created_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | item_block_assignments | id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | item_block_assignments | item_id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | item_block_assignments | quantity | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | items | created_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | items | donator_id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | items | id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | items | name | VARCHAR(200) | nein | BIZ | KEEP | Altlast (D11): Preisname; kann Spendernamen enthalten (D6), Stichprobenprüfung nötig |
| public | items | notes | TEXT | ja | FREETEXT | DUMMY_TEXT(len) | Altlast (D11): Freitext kann PII enthalten (D6/D13); nicht-NULL wird durch Platzhaltertext gleicher Längenklasse ersetzt, NULL bleibt NULL |
| public | items | quantity | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | items | raffle_end_day | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | items | raffle_start_day | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | items | unit_price | NUMERIC(10, 2) | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | items | updated_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | items | year | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | winning_number | created_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | winning_number | customer_id | INTEGER | nein | TECH | KEEP | Altlast (D11): Verteilung Gewinnzahlen pro Kunde bleibt erhalten; NULL = noch nicht beanspruchte Zahl |
| public | winning_number | id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | winning_number | number | INTEGER | nein | BIZ | KEEP | Altlast (D11): Losnummer; ohne Kundenbezug kein Personenbezug |
| public | winning_number | year | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | year_context | current_year | INTEGER | nein | BIZ | KEEP |  |
| public | year_context | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | year_context | updated_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | year_metadata | created_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | year_metadata | highest_ticket_number | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | year_metadata | id | INTEGER | nein | TECH | KEEP | Altlast (D11): Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | year_metadata | max_double_winners | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | year_metadata | max_triple_winners | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |
| public | year_metadata | updated_at | TIMESTAMP | nein | TECH | KEEP | Altlast (D11): Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | year_metadata | year | INTEGER | nein | BIZ | KEEP | Altlast (D11): wie org_* |

## Quellen außerhalb von Tabellen

Regeln für Dateien, Logs und Schlüsselmaterial. Kürzel: `EXCLUDE` = wird nie in die Testumgebung übernommen.

| id | source | location | content | rule | notes |
| --- | --- | --- | --- | --- | --- |
| F1 | Export-Dateien | `instance/exports/*.xlsx` | Nur noch vom CLI-Befehl `flask export-draws` geschrieben (Versandliste mit Namen und Adressen); HTTP-Exporte inkl. Druckerei-Liste mit Claim-Secrets werden seit AT-372 im Speicher erzeugt und nie abgelegt. Ältere Dateien können noch vorhanden sein | EXCLUDE | Werden laut `purge_stale_export_files` nach 24 Stunden gelöscht; nie kopieren, in der Testumgebung neu erzeugen |
| F2 | Spender-Logos | `instance/uploads/donator_logos/org_<uuid>/<id>.<ext>` | Hochgeladene Bilder, evtl. Fotos oder Marken von Einzelpersonen | EXCLUDE, Platzhalter | Pro Zeile mit `logo_path` ein neutrales Platzhalterbild gleicher Endung schreiben, damit keine toten Links entstehen. Der Ordner wird mit der Organisation endgültig gelöscht; Ordner ohne Organisation entfernt `flask cleanup-org-logos --execute` (ohne Option nur Liste) |
| F3 | Anwendungs-Logs | stdout (JSON, `RequestContextFilter`) | `user_id`, `organization_id`, `request_id`, Pfad, Statuscode, Dauer; bei Fehlern Stacktraces | EXCLUDE | Pfade enthalten Slug und IDs; Fehlermeldungen können Datenwerte enthalten. Nie in Test übernehmen |
| F4 | Datenbank-Backups | siehe `devops/database/backup.md` | Vollständige Dumps inklusive aller PII | EXCLUDE | Quelle des Spiegels (D15): das verschlüsselte Backup wird nur auf dem Homeserver in eine Staging-Datenbank entschlüsselt und dort anonymisiert. Die Backup-Dateien selbst werden nie gespiegelt oder in die Testumgebung kopiert |
| F5 | Donator-XLSX-Import | Request-Body, nur im Speicher | Hochgeladene Tabelle mit Spenderdaten | n/a | Das Backend legt die Datei nicht ab; im Code kein Schreibzugriff gefunden |
| F6 | Claim-Secret-Schlüssel | Umgebungsvariable `CLAIM_SECRET_ENCRYPTION_KEY` | Fernet-Schlüssel für `winning_number` | EXCLUDE | Test braucht einen eigenen Schlüssel. Der Standardwert im Code (`config.py`) darf nie produktiv sein; Testumgebung ebenfalls explizit setzen |
| F7 | Weitere Secrets | `SECRET_KEY`, `JWT_SECRET_KEY`, VAPID-Schlüssel, Datenbankpasswörter | Signier- und Zugangsschlüssel | EXCLUDE | Test erhält eigene Werte, damit Tokens und Push-Aufrufe aus Prod dort wertlos sind |
| F8 | Schemanamen | `org_<uuid>` | Organisations-ID im Namen | KEEP | Technische Kennung, siehe D3 und D8 |
