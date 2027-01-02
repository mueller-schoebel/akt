# PII-Inventar: Schema `public`

> **Status: Entwurf – rechtliche Einordnung (anonymisiert vs. pseudonymisiert) und Freigabe durch den Verantwortlichen stehen aus.** Ticket AT-259; Begriffe und Regelkürzel siehe [README](README.md).

Gemeinsames Schema aller Organisationen. Quelle der Spalten: SQLAlchemy-Modelle (Default-Bind) und Alembic-Branch `default`, abgeglichen (siehe README, Abschnitt Herleitung). Regeln pro Spalte; Tabellenzeilen sind für AT-260 maschinenlesbar.

## Konten und Anmeldung

| schema | table | column | type | null | category | rule | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| public | user | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | user | email | VARCHAR(120) | nein | DIRECT | PSEUDO(K,email) | `u-<hex12>@example.invalid`; UNIQUE je Org |
| public | user | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | user | is_active | BOOLEAN | nein | BIZ | KEEP |  |
| public | user | last_login | TIMESTAMP | ja | BEHAV | KEEP | Anmeldezeitpunkt; Sekundengenauigkeit siehe D5 |
| public | user | organization_id | UUID | nein | TECH | KEEP | FK auf organizations |
| public | user | password_hash | VARCHAR(255) | nein | CRED | UNUSABLE_HASH | Nie kopieren (D10) |
| public | user | role | VARCHAR(20) | nein | BIZ | KEEP | user/admin |
| public | user | token_version | INTEGER | nein | TECH | KEEP | Revocation-Zähler (Token-Claim `tv`, AT-348), kein Personenbezug |
| public | user | username | VARCHAR(80) | nein | DIRECT | PSEUDO(K,username) | `user-<hex8>`; UNIQUE je Org; Test-Admins legt AT-262 separat an (`flask create-test-accounts`, D10) |
| public | super_admin | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | super_admin | email | VARCHAR(120) | nein | DIRECT | DELETE_ROWS | wie username |
| public | super_admin | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | super_admin | password_hash | VARCHAR(255) | nein | CRED | DELETE_ROWS | Nie kopieren |
| public | super_admin | token_version | INTEGER | nein | TECH | KEEP | Revocation-Zähler (Token-Claim `tv`, AT-348), kein Personenbezug |
| public | super_admin | username | VARCHAR(80) | nein | DIRECT | DELETE_ROWS | Plattformbetreiber; Tabelle wird nicht gespiegelt, AT-262 (`flask create-test-accounts`) legt Test-Super-Admin aus der Umgebung an |
| public | customer_account | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | customer_account | email | VARCHAR(255) | nein | DIRECT | PSEUDO(K,email) | `a-<hex12>@example.invalid`; Login-Name des Kundenkontos, UNIQUE-Index bleibt erfüllbar (Kollision: Suffix) |
| public | customer_account | first_name | VARCHAR(100) | ja | DIRECT | DUMMY_NAME(len) | Vorname; aus Wörterbuch, deterministisch via K, Längenklasse ±1 erhalten; NULL/leer bleibt |
| public | customer_account | id | UUID | nein | TECH | KEEP | UUID; Schlüssel für Org-Verweise (D3) |
| public | customer_account | last_name | VARCHAR(100) | ja | DIRECT | DUMMY_NAME(len) | Nachname; wie Vorname |
| public | customer_account | notify_on_door_open | BOOLEAN | nein | BEHAV | KEEP | Einwilligungsnahe Präferenz, boolesch (D9) |
| public | customer_account | notify_on_win | BOOLEAN | nein | BEHAV | KEEP | wie notify_on_door_open |
| public | customer_account | password_hash | VARCHAR(255) | nein | CRED | UNUSABLE_HASH | Nie kopieren. Konstante unbrauchbare Hash-Zeichenkette; Test-Logins legt AT-262 separat an (`flask create-test-accounts`, D10) |
| public | customer_account | token_version | INTEGER | nein | TECH | KEEP | Revocation-Zähler (Token-Claim `tv`, AT-348), kein Personenbezug |
| public | customer_account | updated_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | customer_account_org_link | customer_account_id | UUID | nein | TECH | KEEP | FK auf customer_account |
| public | customer_account_org_link | first_claimed_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | customer_account_org_link | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | customer_account_org_link | organization_id | UUID | nein | TECH | KEEP | FK auf organizations |
| public | token_blacklist | customer_account_id | UUID | ja | TECH | DELETE_ROWS |  |
| public | token_blacklist | expires_at | TIMESTAMP | nein | BEHAV | DELETE_ROWS |  |
| public | token_blacklist | family_id | VARCHAR(36) | ja | CRED | DELETE_ROWS | Sitzungsfamilie (`fid`-Claim, AT-326); Tabelle wird nicht gespiegelt |
| public | token_blacklist | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | token_blacklist | jti | VARCHAR(36) | nein | CRED | DELETE_ROWS | JWT-Kennung; Tabelle wird nicht gespiegelt, da Tokens der Quellumgebung im Test wertlos sind |
| public | token_blacklist | revoked_at | TIMESTAMP | nein | BEHAV | DELETE_ROWS |  |
| public | token_blacklist | token_type | VARCHAR(10) | nein | CRED | DELETE_ROWS |  |
| public | token_blacklist | user_id | INTEGER | ja | TECH | DELETE_ROWS |  |
| public | user_permissions | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | user_permissions | feature | VARCHAR(50) | nein | BIZ | KEEP | Feature-Name |
| public | user_permissions | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | user_permissions | user_id | INTEGER | nein | TECH | KEEP | FK auf user |

## Push-Abonnements

Entschieden (D9, 2026-10-22): Tabelle nicht spiegeln (`DELETE_ROWS`). Die Alternative mit Dummy-Endpunkten wird nicht umgesetzt.

| schema | table | column | type | null | category | rule | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| public | push_subscription | auth | VARCHAR(255) | nein | CRED | DELETE_ROWS | Schlüsselmaterial; nie in Test |
| public | push_subscription | consent_timestamp | TIMESTAMP | nein | BEHAV | DELETE_ROWS | Einwilligungsnachweis, Art. 7 DSGVO; gehört zur Prod-Zeile (D9) |
| public | push_subscription | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | push_subscription | customer_account_id | UUID | nein | TECH | KEEP | nur falls Zeilen behalten werden (D9) |
| public | push_subscription | endpoint | TEXT | nein | CRED | DELETE_ROWS | Push-Endpunkt ist ein geräte- und nutzerbezogener Zugangs-URL; Tabelle wird nicht gespiegelt (D9) |
| public | push_subscription | id | UUID | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | push_subscription | p256dh | VARCHAR(255) | nein | CRED | DELETE_ROWS | Schlüsselmaterial; nie in Test |
| public | push_subscription | user_agent | VARCHAR(500) | ja | QUASI | DELETE_ROWS | Browser-Kennung, Fingerprinting-Merkmal |

## Plattform, Organisationen, Nutzungsereignisse

| schema | table | column | type | null | category | rule | notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| public | organizations | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | organizations | currency | VARCHAR(3) | nein | BIZ | KEEP |  |
| public | organizations | customer_retention_months | INTEGER | ja | BIZ | KEEP | Einstellung der Aufbewahrungsfrist (AT-208), kein Personenbezug |
| public | organizations | deleted_at | TIMESTAMP | ja | TECH | KEEP | Soft-gelöschte Orgs (deleted_at nicht NULL) werden gar nicht gespiegelt (D17) |
| public | organizations | donor_retention_months | INTEGER | ja | BIZ | KEEP | Einstellung der Aufbewahrungsfrist (AT-208), kein Personenbezug |
| public | organizations | id | UUID | nein | TECH | KEEP | Bestimmt den Schemanamen org_<uuid> |
| public | organizations | is_demo | BOOLEAN | nein | BIZ | KEEP |  |
| public | organizations | name | VARCHAR(200) | nein | ORG | KEEP | Name des Vereins (juristische Person); D8 |
| public | organizations | pwa_enabled | BOOLEAN | nein | BIZ | KEEP |  |
| public | organizations | slug | VARCHAR(200) | nein | ORG | KEEP | Teil der Claim-URL; D8 |
| public | app_settings | key | VARCHAR(100) | nein | BIZ | KEEP | Allowlist der Schlüssel in AT-260 (heute demo_feature_enabled, demo_org_lifetime_minutes, demo_org_pwa_default_enabled, org_retention_days, retention_default_customer_months, retention_default_donor_months, xlsx_import_enabled, job_last_attempt_apply_retention, job_last_attempt_purge_expired_tokens, job_last_attempt_purge_expired_usage_events, job_last_attempt_purge_stale_pii, job_last_success_apply_retention, job_last_success_purge_expired_tokens, job_last_success_purge_expired_usage_events, job_last_success_purge_stale_pii); zusätzlich je Organisation `xlsx_import_enabled:<Organisations-ID>` (Überschreibung des globalen Schalters, #48; `APP_SETTINGS_ORG_OVERRIDE_FLAGS`), kein Personenbezug; unbekannter Schlüssel führt zum Abbruch |
| public | app_settings | value | VARCHAR(500) | nein | BIZ | KEEP | Nur Werte der Allowlist-Schlüssel und der Überschreibungen je Organisation (`true`/`false`) |
| public | usage_events | created_at | TIMESTAMP | nein | TECH | KEEP | Zeitstempel; Sekundengenauigkeit siehe D5 |
| public | usage_events | event_type | VARCHAR(50) | nein | BEHAV | KEEP | Anonymes Produktereignis, enthält keine Nutzerkennung |
| public | usage_events | id | INTEGER | nein | TECH | KEEP | Technischer Schlüssel, kein Personenbezug allein; Verknüpfungen bleiben erhalten (D3) |
| public | usage_events | org_id | UUID | nein | TECH | KEEP | FK auf organizations |
| public | usage_events | year | INTEGER | ja | BEHAV | KEEP |  |
