# PII-Inventar: Schema `org_<uuid>` (Preise, Blöcke, Ziehung, Verwaltung)

> **Status: Entwurf – rechtliche Einordnung (anonymisiert vs. pseudonymisiert) und Freigabe durch den Verantwortlichen stehen aus.** Ticket AT-259; Begriffe und Regelkürzel siehe [README](README.md).

Tabellen in jedem `org_<uuid>`-Schema ohne direkten Personenbezug. Freitextfelder (`notes`, `items.name`) können dennoch PII enthalten und sind entsprechend markiert. Die Tabelle `alembic_version_org` (Migrationsstand) bleibt unverändert.

## Preise und Blöcke

| schema | table | column | type | null | category | rule | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| org_* | items | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | items | donator_id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | items | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | items | name | VARCHAR(200) | nein | BIZ | KEEP | Preisname; kann Spendernamen enthalten (D6), Stichprobenprüfung nötig |
| org_* | items | notes | TEXT | ja | FREETEXT | DUMMY_TEXT(len) | Freitext kann PII enthalten (D6/D13); nicht-NULL wird durch Platzhaltertext gleicher Längenklasse ersetzt, NULL bleibt NULL |
| org_* | items | quantity | INTEGER | nein | BIZ | KEEP |  |
| org_* | items | raffle_as_single_block | BOOLEAN | nein | BIZ | KEEP |  |
| org_* | items | raffle_end_day | INTEGER | nein | BIZ | KEEP |  |
| org_* | items | raffle_start_day | INTEGER | nein | BIZ | KEEP |  |
| org_* | items | unit_price | NUMERIC(10, 2) | nein | BIZ | KEEP |  |
| org_* | items | updated_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | items | year | INTEGER | nein | BIZ | KEEP |  |
| org_* | blocks | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | blocks | end_day | INTEGER | nein | BIZ | KEEP |  |
| org_* | blocks | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | blocks | name | VARCHAR(100) | nein | BIZ | KEEP | Blockname, administrativ |
| org_* | blocks | notes | TEXT | ja | FREETEXT | DUMMY_TEXT(len) | Freitext kann PII enthalten (D6/D13); nicht-NULL wird durch Platzhaltertext gleicher Längenklasse ersetzt, NULL bleibt NULL |
| org_* | blocks | start_day | INTEGER | nein | BIZ | KEEP |  |
| org_* | blocks | updated_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | item_block_assignments | block_id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | item_block_assignments | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | item_block_assignments | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | item_block_assignments | item_id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | item_block_assignments | quantity | INTEGER | nein | BIZ | KEEP |  |

## Ziehung und Jahre

| schema | table | column | type | null | category | rule | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| org_* | draw_result | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | draw_result | draw_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | draw_result | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | draw_result | single_day_donator_ids | JSON | ja | TECH | KEEP | Liste der Spender-IDs, deren Preise diese Ziehung an einem Tag verlost hat; nur technische Schlüssel, keine Namen; Verknüpfungen bleiben erhalten (D3); NULL = nicht erfasst |
| org_* | draw_result | superseded_at | TIMESTAMP | ja | TECH | KEEP | Zeitpunkt, zu dem eine neuere Ziehung des Jahres diese ersetzt hat; NULL = aktuelle Ziehung |
| org_* | draw_result | total_assigned | INTEGER | nein | BIZ | KEEP |  |
| org_* | draw_result | total_items | INTEGER | nein | BIZ | KEEP |  |
| org_* | draw_result | updated_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | draw_result | year | INTEGER | nein | BIZ | KEEP |  |
| org_* | year_metadata | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | year_metadata | highest_ticket_number | INTEGER | nein | BIZ | KEEP |  |
| org_* | year_metadata | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | year_metadata | max_double_winners | INTEGER | nein | BIZ | KEEP |  |
| org_* | year_metadata | max_triple_winners | INTEGER | nein | BIZ | KEEP |  |
| org_* | year_metadata | updated_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | year_metadata | year | INTEGER | nein | BIZ | KEEP |  |
| org_* | delivery_methods | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | delivery_methods | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | delivery_methods | is_default | BOOLEAN | nein | BIZ | KEEP |  |
| org_* | delivery_methods | name | VARCHAR(100) | nein | BIZ | KEEP | Admin-konfigurierter Name |
| org_* | delivery_methods | year | INTEGER | nein | BIZ | KEEP |  |
| org_* | notification_log | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| org_* | notification_log | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | notification_log | notification_type | VARCHAR(20) | nein | BIZ | KEEP |  |
| org_* | notification_log | notified_date | DATE | nein | BEHAV | KEEP | Datum eines Benachrichtigungslaufs, ohne Personenbezug |
| org_* | demo_calendar_override | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| org_* | demo_calendar_override | simulated_date | DATE | ja | BIZ | KEEP | Demo-Funktion |
| org_* | demo_calendar_override | updated_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
