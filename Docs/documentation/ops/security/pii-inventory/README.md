# PII-Inventar und Anonymisierungsregeln für die Testumgebung

> **Status: Entwurf – rechtliche Einordnung (anonymisiert vs. pseudonymisiert) und Freigabe durch den Verantwortlichen stehen aus.**

Ticket AT-259 (technischer Entwurf). Dieses Inventar legt fest, welche Spalten personenbezogene Daten oder Geheimnisse enthalten und wie sie beim Spiegeln der Produktionsdaten in die Testumgebung ersetzt werden. Es ist die Voraussetzung für `flask anonymize-db` (AT-260). Es enthält bewusst keine rechtlichen Schlussfolgerungen; offene Fragen stehen in der Tabelle unten.

## Dokumente

| Datei | Inhalt |
| --- | --- |
| [public-schema.md](public-schema.md) | Schema `public`: Konten, Anmeldung, Push, Organisationen, Nutzungsereignisse |
| [org-schema-people.md](org-schema-people.md) | Schema `org_<uuid>`: Kunden, Spender, Gewinnzahlen, Zuteilungen |
| [org-schema-other.md](org-schema-other.md) | Schema `org_<uuid>`: Preise, Blöcke, Ziehung, Verwaltung |
| [legacy-and-files.md](legacy-and-files.md) | Altlast-Tabellen in `public`, Dateien, Logs, Schlüsselmaterial |

## Herleitung und Abdeckung

Die Spaltenliste wurde zweifach erhoben und abgeglichen:

1. **Aus den Alembic-Migrationen**: eine leere Postgres-Instanz wurde mit `flask db upgrade default@head` migriert und mit `apply_org_migrations` um ein `org_<uuid>`-Schema ergänzt. Danach wurde per SQLAlchemy-Inspector aus `information_schema` gelesen.
2. **Aus den SQLAlchemy-Modellen**: `db.metadatas` (Default-Bind gleich `public`, Bind `org` gleich `org_*`).

Beide Listen stimmen in Tabellen- und Spaltennamen überein, mit einer Ausnahme: Die Migrationen legen in `public` zusätzlich elf Altlast-Tabellen an (82 Spalten), die kein Modell mehr verwendet (siehe `legacy-and-files.md`). Die Hilfsskript-Ausgabe lässt sich jederzeit reproduzieren:

```bash
cd App/Backend
DATABASE_URL=postgresql://... PYTHONPATH=. python scripts/pii_inventory_columns.py --source db
PYTHONPATH=. python scripts/pii_inventory_columns.py --source models
DATABASE_URL=postgresql://... PYTHONPATH=. python scripts/pii_inventory_columns.py --diff
```

Das Skript wird weder von Lint noch von CI aufgerufen; die Dokumente sind statisches Markdown. Mehrere vorhandene `org_*`-Schemas werden zusammengefasst und müssen identisch sein.

| Bereich | Tabellen | Spalten |
| --- | --- | --- |
| `public` (aktiv) | 10 | 61 |
| `org_*` (je Organisation) | 12 | 96 |
| `public` (Altlast) | 11 | 82 |
| Summe | 33 | 239 |

Nicht erfasst sind `alembic_version` und `alembic_version_org` (Migrationsstand, bleiben unverändert).

## Tabellenformat und Regelkürzel

Jede Tabelle hat die Spalten `schema | table | column | type | null | category | rule | notes`. `schema` ist `public` oder `org_*`. Eine Zeile je Spalte; `rule` und `category` sind ein festes Vokabular, `notes` ist Freitext.

| category | Bedeutung |
| --- | --- |
| DIRECT | Direkte Kennung (Name, E-Mail, Telefon, Straße) |
| QUASI | Quasi-Kennung (Ort, Postleitzahl, Hausnummer, Browser-Kennung) |
| FREETEXT | Freitext, der PII enthalten kann |
| CRED | Geheimnis (Passwort-Hash, Token, Claim-Secret, Push-Schlüssel) |
| BEHAV | Verhalten oder Präferenz (Anmeldezeit, Benachrichtigungswunsch) |
| TECH | Technischer Schlüssel oder Zeitstempel |
| BIZ | Fachdaten ohne Personenbezug |
| ORG | Daten der Organisation (Verein) |

| rule | Bedeutung |
| --- | --- |
| KEEP | Wert unverändert übernehmen |
| DUMMY_NAME(len), DUMMY_ORG_NAME(len), DUMMY_PHONE(len), DUMMY_STREET(len), DUMMY_HOUSENO(len), DUMMY_CITY, DUMMY_URL | Ersatzwert aus Wörterbuch oder Muster, deterministisch aus dem Pseudonym-Schlüssel K gewählt; `(len)`: Längenklasse des Originals bleibt erhalten |
| DUMMY_TEXT(len) | Platzhaltertext gleicher Längenklasse; nur nicht-NULL-Werte |
| PSEUDO(K,format) | Deterministisches Pseudonym `HMAC-SHA256(K, domain und normalisierter Wert)`, formatiert; ergibt über alle Tabellen denselben Wert |
| GENERALIZE(plz,2) | Erste 2 Stellen bleiben, Rest aus K |
| JSON_MAP | JSON-Spalte: pro Schlüssel Regel der gleichnamigen Spalte, unbekannte Schlüssel entfernen |
| REGEN_SECRET | Geheimnis wird neu erzeugt und mit Schlüsseln der Testumgebung gebildet, nie kopiert |
| UNUSABLE_HASH | Feste, nicht anmeldbare Hash-Zeichenkette statt des Passwort-Hashs |
| KEEP_PATH | Pfadwert bleibt, die Datei dahinter wird ersetzt |
| DELETE_ROWS | Tabelle wird nicht gespiegelt; die Spalte steht nur der Vollständigkeit halber da |

## Globale Regeln

- **G1 NULL bleibt NULL.** Leere Strings bleiben leer. Die Verteilung gefüllter und leerer Felder bleibt so erhalten.
- **G2 Konsistenz.** Derselbe Eingabewert ergibt überall denselben Ersatzwert (E-Mail von `customer_account` und `customer`, Adresse in `customer`, `address_snapshot` und `pending_contact_change`). Ohne diese Regel würden JSON-Kopien und Spalten auseinanderlaufen.
- **G3 Eindeutigkeit.** Wo ein UNIQUE-Index besteht (`customer_account.email`, `user (organization_id, username/email)`), prüft AT-260 Kollisionen und hängt ein Suffix an.
- **G4 Verteilungen bleiben.** Anzahl Gewinnzahlen je Kunde, Zuteilungen je Preis, Postleitzahl-Region, Namenslängen und Füllgrad der Felder bleiben erhalten. Fremdschlüssel werden nicht neu verteilt.
- **G5 Reihenfolge.** Zuerst `customer_account`, dann `customer` (wegen `portal_account_id`), danach JSON-Spalten. Umgesetzt als eine Transaktion auf einer Kopie, nie auf der Produktionsdatenbank.
- **G6 Geheimnisse.** Claim-Secrets, Push-Endpunkte und -Schlüssel, Passwort-Hashes und Token-Kennungen verlassen die Produktion nie. Die Testumgebung hat eigene Schlüssel (F6, F7).
- **G7 Ausschluss.** Soft-gelöschte Organisationen (`deleted_at` nicht NULL) werden nicht gespiegelt (D17).
- **G8 Kein Rückweg.** K existiert nur im Spiegel-Job; die Lebensdauer legt D2 fest.

## Entschiedene Punkte

Max hat die folgenden Punkte am 2026-10-22 entschieden (D1, D3, D5 und D16 in einer zweiten Runde am selben Tag). Die Werte in `App/Backend/app/core/anonymize/config.py` und die Regeln in den Tabellen entsprechen diesem Stand.

| id | Entscheidung | Datum | Hinweis |
| --- | --- | --- | --- |
| D1 | Ziel: Das Ergebnis muss **anonymisiert** sein, nicht nur pseudonymisiert. Daraus folgen die geänderten Entscheidungen D3 und D5 sowie der Nachweis D16. Die rechtliche Einordnung (GBR-43) und die Rechtsgrundlage der Verarbeitung bleiben Sache des Verantwortlichen beziehungsweise der Rechtsberatung | 2026-10-22 | Umsetzung über D3, D5, D16 in `config.py` |
| D2 | K wird je Lauf verworfen; es gibt keine Verknüpfung zwischen Läufen | 2026-10-22 | `PSEUDONYM_KEY_POLICY = "per_run"` |
| D3 | Geändert (D1): Technische IDs (Integer, UUID) der personen- und geschäftsbezogenen Tabellen werden **je Lauf neu vergeben**, konsistent über alle Fremdschlüssel (auch schemaübergreifend, z. B. `customer.portal_account_id` → `customer_account.id`); Sequenzen werden auf das neue Maximum gesetzt. Organisations-IDs und damit die Schemanamen `org_<uuid>` bleiben: Vereine sind keine Personen, Name und Slug bleiben ohnehin (D8), und die Org-ID verknüpft keine Person | 2026-10-22 | `REMAP_TECHNICAL_IDS = True`, `REMAP_EXCLUDED_TABLES`, `NON_FK_ID_REFERENCES` |
| D4 | Postleitzahl: 2 Stellen bleiben, Ort wird ersetzt | 2026-10-22 | `PLZ_KEEP_DIGITS = 2` |
| D5 | Geändert (D1): Alle Datums- und Zeitspalten einer Organisation werden **je Lauf um einen zufälligen Versatz** verschoben (1 bis N Tage, Vorzeichen zufällig, N = 30). Der Versatz stammt aus dem Laufschlüssel K und wird nie protokolliert; Reihenfolge und Abstände innerhalb einer Organisation bleiben. Nicht verschoben: `draw_assignments.draw_date` und `demo_calendar_override.simulated_date` (Adventstag-Bedeutung) sowie die ganzzahligen Felder `year`, `raffle_start_day`/`raffle_end_day`, `start_day`/`end_day` | 2026-10-22 | `TIMESTAMP_MODE = "shift_per_org"`, `TIMESTAMP_SHIFT_MAX_DAYS`, `TIMESTAMP_SHIFT_EXCLUDED` |
| D6 | Notizen werden ersetzt (`items.notes`, `blocks.notes`); `items.name` bleibt | 2026-10-22 | Stichprobenprüfung auf Spendernamen in `items.name` bleibt Pflicht |
| D7 | Alle Spender werden immer ersetzt, auch Firmen. Einzelunternehmer gelten als Personen, weil die Unterscheidung im Datenmodell nicht sicher ist | 2026-10-22 | `donators` in `rules_org.py` und `rules_legacy.py`: Name, E-Mail, Telefon und Anschrift ersetzt |
| D8 | Vereinsname und Slug (`organizations`) bleiben; ein Verein ist keine Person | 2026-10-22 | `KEEP` in `rules_public.py` |
| D9 | Push-Abonnements werden nicht gespiegelt und nicht mit Dummy-Endpunkten behalten. `notify_on_*`-Flags bleiben, sind ohne Abo aber wirkungslos | 2026-10-22 | `push_subscription` als `DELETE_ROWS` in `rules_public.py` |
| D10 | Passwort-Hashes werden durch einen unbrauchbaren Wert ersetzt. Testkonten kommen aus `flask create-test-accounts`; Zugang nur für Personen mit Zugriff auf das GitHub-Environment `test` | 2026-10-22 | `UNUSABLE_PASSWORD_HASH` in `config.py` |
| D11 | Die Altlast-Tabellen in `public` werden in Produktion zuerst auf Inhalt geprüft (Mensch, lesende Abfrage). Sind sie leer, werden sie per Migration entfernt (eigenes Ticket). Bis dahin gilt: gleiche Regeln, Abbruch falls nicht leer | 2026-10-22 | `LEGACY_TABLE_POLICY = "abort_if_not_empty"`; Inhaltsprüfung in Produktion steht noch aus |
| D12 | Export-Dateien, Logos und Logs werden nie gespiegelt. Logos werden durch Platzhalter ersetzt | 2026-10-22 | F1 bis F3 in `legacy-and-files.md`; `logo_path` als `KEEP_PATH` in `rules_org.py`. Platzhalterbilder sind im Code noch nicht umgesetzt |
| D13 | Ja, Freitexte können besondere Kategorien (Art. 9 DSGVO) enthalten → alle Notizfelder werden ersetzt (bestätigt) | 2026-10-22 | Gilt für alle `notes`-Spalten (`DUMMY_TEXT(len)`), auch in den Altlast-Tabellen |
| D15 | Quelle des Spiegels ist das verschlüsselte Backup; Entschlüsselung nur auf dem Homeserver; Zugriff auf Rohdaten nur durch Max; Staging-Dump wird direkt nach dem Lauf gelöscht | 2026-10-22 | Betrifft F4 in `legacy-and-files.md` |
| D16 | Jeder Lauf weist Anonymität automatisch nach und bricht bei Verstoß ab: (a) Leak-Prüfung, kein Originalwert in Nicht-`KEEP`-Spalten (auch JSON); (b) k-Anonymität k ≥ 5 je Organisation über PLZ-Region (2 Stellen), Namenslängen-Klasse, Anzahl-Gewinnnummern-Bucket, Liefermethode und Jahr; zu kleine Gruppen werden automatisch vergröbert (PLZ auf 1 Stelle, dann PLZ und Liefermethode unterdrückt) und neu geprüft; (c) Verknüpfungstest gegen die vorher nur im Speicher gehaltenen Rohsignaturen, keine eindeutigen Treffer erlaubt; (d) Kennzahlen-Protokoll ohne Datenwerte | 2026-10-22 | `K_ANONYMITY_MIN = 5`, `LINKAGE_MAX_UNIQUE_MATCHES = 0`; `flask anonymize-db --report <pfad>` |
| D17 | Soft-gelöschte Organisationen werden nicht gespiegelt, Demo-Organisationen bleiben | 2026-10-22 | `MIRROR_SOFT_DELETED_ORGS = False`, `MIRROR_DEMO_ORGS = True` in `config.py` |

## Offene Entscheidungen

Die folgenden Fragen sind noch nicht entschieden (D1 bis D13 und D15 bis D17 stehen oben). Die Regelvorschläge in den Tabellen sind der technische Default und gelten bis zur Klärung als vorläufig.

| id | Frage | Technischer Default im Entwurf | Zuständig |
| --- | --- | --- | --- |
| D14 | Deckt der AV-Vertrag Betrieb und Zugriff auf die Testumgebung? Wie hängt die Aufbewahrung der Testdaten an AT-208? | Befund AV-Vertrag (Verein): deckt Verarbeitung auf eigenem Server und netcup ab, erwähnt Testumgebung, Spiegelung und Homeserver-Staging nicht. § 4 (Weisungsgebundenheit): schriftliche Weisung bzw. Ergänzung nötig für Zweck (Test mit anonymisierten Daten), Ort (Homeserver DE), Quelle (verschlüsseltes Backup) und Löschung des Staging-Dumps. Backup-Aufbewahrungsfrist laut Anlage 1 dem Auftraggeber noch schriftlich mitzuteilen | Verantwortlicher, Betrieb |

## Verhältnis zur Aufbewahrung in Produktion

Dieses Inventar regelt den Spiegel in die Testumgebung. Die Anonymisierung in Produktion nach Ablauf der Frist (`flask apply-retention`) nutzt dieselben Kategorien (DIRECT, QUASI, FREETEXT werden geleert, CRED neu erzeugt) und behandelt zusätzlich Logo-Dateien und Kundenkonten. Was sie je Tabelle tut, steht in retention-analysis.md §7. `notification_log` wurde dafür geprüft: kein Personenbezug.

## Abhängigkeiten

GBR-43 (Regel Pseudonymisierung, berechtigtes Interesse, Einwilligung), AT-208 (Aufbewahrung), Abstimmung mit dem Verantwortlichen (Verein), AV-Vertrag. Die Akzeptanz des Tickets verlangt zusätzlich die Freigabe dieses Dokuments durch den Verantwortlichen; sie ist nicht erfolgt.
