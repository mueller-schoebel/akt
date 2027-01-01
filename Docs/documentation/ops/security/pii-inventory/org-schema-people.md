# PII-Inventar: Schema `org_<uuid>` (Personen und Gewinnzahlen)

> **Status: Entwurf – rechtliche Einordnung (anonymisiert vs. pseudonymisiert) und Freigabe durch den Verantwortlichen stehen aus.** Ticket AT-259; Begriffe und Regelkürzel siehe [README](README.md).

Jede Organisation hat ein eigenes Schema `org_<uuid>` mit identischer Struktur (Alembic-Branch `org`). Die Zeilen gelten für jedes dieser Schemas und tragen deshalb `org_*`. Dieses Dokument enthält die Tabellen mit Personenbezug.

## Kunden

| schema | table | column | type | null | category | rule | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| org_* | customer | city | VARCHAR(100) | ja | QUASI | DUMMY_CITY | Ortsname aus Wörterbuch, deterministisch via K (D4) |
| org_* | customer | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | customer | data_origin | VARCHAR(20) | ja | TECH | KEEP | Wer den Kunden angelegt hat (#176): `organizer` oder `customer` (Kunden-App); NULL = unbekannt |
| org_* | customer | email | VARCHAR(255) | ja | DIRECT | PSEUDO(K,email) | `c-<hex12>@example.invalid`; gleiche Eingabe liefert gleiche Ausgabe über alle Tabellen (Konsistenz-Regel G2) |
| org_* | customer | first_name | VARCHAR(100) | nein | DIRECT | DUMMY_NAME(len) | Vorname; aus Wörterbuch, deterministisch via K, Längenklasse ±1 erhalten; NULL/leer bleibt |
| org_* | customer | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | customer | last_name | VARCHAR(100) | nein | DIRECT | DUMMY_NAME(len) | Nachname; wie Vorname |
| org_* | customer | notes | TEXT | ja | FREETEXT | DUMMY_TEXT(len) | Freitext kann PII enthalten (D6/D13); nicht-NULL wird durch Platzhaltertext gleicher Längenklasse ersetzt, NULL bleibt NULL |
| org_* | customer | pending_contact_change | JSON | ja | DIRECT | JSON_MAP | JSON-Schlüssel first_name/last_name/street/city/postal_code erhalten die Regel der gleichnamigen Spalte; requested_at KEEP; unbekannte Schlüssel entfernen |
| org_* | customer | phone | VARCHAR(50) | ja | DIRECT | DUMMY_PHONE(len) | Fiktive Nummer aus reserviertem Bereich, Länge/Format-Klasse erhalten |
| org_* | customer | portal_account_id | UUID | ja | TECH | KEEP | UUID-Verweis auf public.customer_account.id (ohne FK); muss mit dessen Regel konsistent bleiben (D3) |
| org_* | customer | postal_code | VARCHAR(20) | ja | QUASI | GENERALIZE(plz,2) | Die ersten 2 Stellen bleiben (Verteilung), Rest via K (D4) |
| org_* | customer | preferred_delivery_method | VARCHAR(100) | ja | BIZ | KEEP | Name einer Liefermethode (Admin-konfiguriert), nicht personenbezogen |
| org_* | customer | street | VARCHAR(200) | ja | DIRECT | DUMMY_STREET(len) | Fiktiver Straßenname plus Hausnummer (Länge der Ziffernfolge erhalten) |
| org_* | customer | updated_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |

## Spender

| schema | table | column | type | null | category | rule | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| org_* | donators | city | VARCHAR(100) | ja | QUASI | DUMMY_CITY | Ortsname aus Wörterbuch, deterministisch via K (D4) |
| org_* | donators | created_at | TIMESTAMP | ja | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | donators | email | VARCHAR(120) | ja | DIRECT | PSEUDO(K,email) | `d-<hex12>@example.invalid`; gleiche Eingabe liefert gleiche Ausgabe über alle Tabellen (Konsistenz-Regel G2) |
| org_* | donators | house_number | VARCHAR(20) | ja | QUASI | DUMMY_HOUSENO(len) | Zufällige Hausnummer gleicher Länge |
| org_* | donators | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | donators | logo_path | VARCHAR(255) | ja | DIRECT | KEEP_PATH | Pfad bleibt; die Datei wird nie kopiert, sondern durch ein neutrales Platzhalterbild ersetzt (siehe other-sources, F2) |
| org_* | donators | name | VARCHAR(100) | nein | DIRECT | DUMMY_ORG_NAME(len) | Spender kann Einzelperson oder Einzelunternehmer sein, daher stets ersetzt (D7) |
| org_* | donators | notes | TEXT | ja | FREETEXT | DUMMY_TEXT(len) | Freitext kann PII enthalten (D6/D13); nicht-NULL wird durch Platzhaltertext gleicher Längenklasse ersetzt, NULL bleibt NULL |
| org_* | donators | phone | VARCHAR(20) | ja | DIRECT | DUMMY_PHONE(len) | Fiktive Nummer aus reserviertem Bereich, Länge/Format-Klasse erhalten |
| org_* | donators | postal_code | VARCHAR(10) | ja | QUASI | GENERALIZE(plz,2) | Die ersten 2 Stellen bleiben (Verteilung), Rest via K (D4) |
| org_* | donators | raffle_items_on_single_day | BOOLEAN | nein | BIZ | KEEP |  |
| org_* | donators | street | VARCHAR(100) | ja | DIRECT | DUMMY_STREET(len) | Fiktiver Straßenname plus Hausnummer (Länge der Ziffernfolge erhalten) |
| org_* | donators | updated_at | TIMESTAMP | ja | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | donators | website_url | VARCHAR(255) | ja | DIRECT | DUMMY_URL | `https://example.invalid/d-<hex8>`; NULL bleibt NULL |

## Gewinnzahlen und Claim-Secrets

| schema | table | column | type | null | category | rule | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| org_* | winning_number | claim_secret_encrypted | TEXT | nein | CRED | REGEN_SECRET | Nie kopieren. Pro Zeile neues UUID4-Secret erzeugen und mit dem Test-Schlüssel CLAIM_SECRET_ENCRYPTION_KEY verschlüsseln (Modell-Konstruktor nutzen) |
| org_* | winning_number | claim_secret_lookup_hash | VARCHAR(64) | nein | CRED | REGEN_SECRET | Aus dem neuen Secret mit dem Test-Schlüssel neu berechnen; Prod-Hash erlaubt Rückschluss auf Prod-Secrets |
| org_* | winning_number | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | winning_number | customer_id | INTEGER | ja | TECH | KEEP | Verteilung Gewinnzahlen pro Kunde bleibt erhalten; NULL = noch nicht beanspruchte Zahl |
| org_* | winning_number | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | winning_number | late_claimed_at | TIMESTAMP | ja | TECH | KEEP | Zeitpunkt einer Einlösung nach der Ziehung des Jahres (#85); NULL = keine späte Einlösung. Genauigkeit siehe D5 |
| org_* | winning_number | number | INTEGER | nein | BIZ | KEEP | Losnummer; ohne Kundenbezug kein Personenbezug |
| org_* | winning_number | year | INTEGER | nein | BIZ | KEEP |  |

## Zuteilungen (Ziehungsergebnis je Gewinn)

| schema | table | column | type | null | category | rule | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| org_* | draw_assignments | address_snapshot | JSON | ja | DIRECT | JSON_MAP | JSON-Schlüssel street/city/postal_code erhalten die Regel der gleichnamigen Spalte; konsistent zur Kundenzeile, falls identisch (G2) |
| org_* | draw_assignments | block_id | INTEGER | ja | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | draw_assignments | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | draw_assignments | delivery_method | VARCHAR(100) | nein | BIZ | KEEP | Name der Liefermethode |
| org_* | draw_assignments | draw_date | DATE | nein | BIZ | KEEP |  |
| org_* | draw_assignments | draw_result_id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | draw_assignments | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | draw_assignments | item_id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | draw_assignments | notes | TEXT | ja | FREETEXT | DUMMY_TEXT(len) | Freitext kann PII enthalten (D6/D13); nicht-NULL wird durch Platzhaltertext gleicher Längenklasse ersetzt, NULL bleibt NULL |
| org_* | draw_assignments | pending_change_request | JSON | ja | DIRECT | JSON_MAP | JSON-Schlüssel street/city/postal_code wie oben, delivery_method und requested_at KEEP; `purge_stale_pii` leert das Feld 180 Tage nach requested_at |
| org_* | draw_assignments | quantity | INTEGER | nein | BIZ | KEEP |  |
| org_* | draw_assignments | status | VARCHAR(20) | nein | BIZ | KEEP | offen/verteilt/... |
| org_* | draw_assignments | winning_number | INTEGER | ja | BIZ | KEEP | Losnummer; Verknüpfung zum Kunden nur über winning_number |
