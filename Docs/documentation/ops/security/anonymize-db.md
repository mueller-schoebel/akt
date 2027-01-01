# Anonymizing a staging database (`flask anonymize-db`)

Replaces personal data in a **copy** of the production database according to the rule list in code. The rules implement the PII inventory ([pii-inventory/README.md](pii-inventory/README.md)); its decisions are exposed as constants (see below). Goal (D1, decided 2026-10-22): the result is **anonymized**, not just pseudonymized: technical ids are reassigned (D3), timestamps shifted (D5) and every run proves anonymity or fails (D16).

## Running it

1. Restore the dump into a **scratch** database, never into the test instance's own database.
2. Mark it as staging (a human or the restore job does this once):

   ```sql
   COMMENT ON DATABASE staging_copy IS 'anonymize-staging';
   ```

3. Run, passing the target explicitly (the env var keeps the password out of `ps`):

   ```bash
   export ANONYMIZE_TARGET_URL=postgresql://user:pass@host:5432/staging_copy
   export ANONYMIZE_PSEUDONYM_KEY=...        # optional under the per_run policy (D2)
   flask anonymize-db            # asks for confirmation; --yes skips it
   flask anonymize-db --yes --report /tmp/anon-report.json   # also write the metrics as JSON
   ```

The pseudonym key K comes from `ANONYMIZE_PSEUDONYM_KEY` or `--key-file`; with the default `per_run` policy a random key is generated when none is given. K is never printed, logged or stored. `CLAIM_SECRET_ENCRYPTION_KEY` of the *running environment* encrypts the regenerated claim secrets; it must differ from production (F6).

## Safety interlock

All of these must hold, otherwise the command exits with an `[anonymize.*]` error before touching data:

| Check | Error code |
| --- | --- |
| Explicit PostgreSQL target URL (no default, the app's own DB is never implied) | `anonymize.target_required`, `anonymize.target_not_postgres` |
| Target is not a database the app is configured for (`SQLALCHEMY_DATABASE_URI`, `org` bind, `DATABASE_URL`, `TEST_DATABASE_URL`, `MAINTENANCE_DATABASE_URL`); with `FLASK_ENV=production` never, otherwise only with `--allow-configured-db` | `anonymize.target_is_configured_db`, `anonymize.target_is_production_db` |
| The database comment starts with `anonymize-staging` | `anonymize.staging_marker_missing` |

The run sets the comment to `anonymize-staging;state=in-progress` and to `state=done` at the end. **`in-progress` after a failure means the copy is tainted** (schemas are committed one by one): restore it before running again. A rerun on a finished copy is safe.

Further preflight aborts: columns without a rule (`anonymize.unclassified_columns`), rows in legacy `public` tables (D11), unknown `app_settings` keys (allowed are `APP_SETTINGS_ALLOWLIST` and, for the flags in `APP_SETTINGS_ORG_OVERRIDE_FLAGS`, `<flag>:<organization id>`), invalid options.

## What happens per schema

`public` first, then each `org_<uuid>`; each schema in **one transaction**, so any failure below rolls that schema back and leaves the copy `in-progress`:

1. Column rules (`table_anonymizer.py`), with the row-level leak check (D16 a, `anonymize.leak_detected`).
2. Timestamp shift (D5, `timestamp_shift.py`): one offset per organization, derived from K (never logged), |offset| between 1 day and `TIMESTAMP_SHIFT_MAX_DAYS`. All `timestamp`/`date` columns and the JSON key `requested_at` move; DATE columns move by the whole-day part. `public` rows with an organization column (`PUBLIC_ORG_COLUMNS`: `user`, `usage_events`, `customer_account_org_link`, `organizations`) use their organization's offset, the rest (for example `customer_account`) a separate `public` offset. Not shifted (`TIMESTAMP_SHIFT_EXCLUDED`): `draw_assignments.draw_date` and `demo_calendar_override.simulated_date`, because they are Advent calendar days; the integer fields `year`, `raffle_*_day`, `start_day`/`end_day` are never touched. A shift near New Year can move a `created_at` into the neighbouring calendar year; `year` columns stay the business year.
3. Org schemas only: anonymity proof (D16 b, c, `anonymity_proof.py`, `anonymity_check.py`).
4. Id remap (D3, `id_remap.py`): every single-column integer/UUID primary key except `REMAP_EXCLUDED_TABLES` (`organizations`, `app_settings`) gets new values (integers: a random permutation of `max+1 .. max+n`; UUIDs: fresh `uuid4`). Referencing foreign keys (any schema) are dropped, rewritten and recreated; undeclared references are listed in `NON_FK_ID_REFERENCES` (`org_*.customer.portal_account_id` is rewritten in the `public` transaction). Sequences continue after the new maximum. JSON columns carry no ids (`JSON_MAP` keeps only the listed keys).

Organization ids, and with them the schema names `org_<uuid>`, are **kept**: an organization is not a person, its name and slug are kept anyway (D8), and the org id links no individual. Known residue: `donators.logo_path` (`KEEP_PATH`) still contains the original donor id in the file name; logos are never mirrored (F2), and the id alone identifies nobody without the production database.

## Anonymity proof (D16)

Quasi-identifiers per customer of an organization: PLZ region (2 digits, D4), name-length class (`NAME_LENGTH_CLASSES`), bucket of the number of winning numbers (0, 1, 2, 3+), preferred delivery method, latest winning-number year. Generalized or suppressed values count as wildcards, so a customer's anonymity set is every customer whose quasi-identifiers are compatible.

| Step | Rule | Failure |
| --- | --- | --- |
| (a) Leak check | No transformed value equals its original (JSON leaves included); constant outputs (`DUMMY_TEXT`, `UNUSABLE_HASH`, `REGEN_SECRET`) are exempt | `anonymize.leak_detected` |
| (b) k-anonymity | Every anonymity set ≥ `K_ANONYMITY_MIN` (5). Customers below k are generalized step by step: PLZ to 1 digit (`1XXXX`), then PLZ suppressed, then delivery method suppressed; re-checked after each step | `anonymize.k_anonymity_violated` (for example an organization with fewer than 5 customers) |
| (c) Linkage test | Raw signatures (quasi-identifiers + `created_at`) are collected before anonymizing and held only in memory; an anonymized customer matching exactly one raw customer is a unique link. At most `LINKAGE_MAX_UNIQUE_MATCHES` (0) allowed | `anonymize.linkage_detected` (expected with `TIMESTAMP_MODE = "keep"`) |
| (d) Report | Metrics only: `k_required`, `k_min`, `generalized_values`, `suppressed_values`, `linkage_checked_rows`, `linkage_unique_matches`, `linkage_rate`, `columns_processed`, `timestamp_columns_shifted`, `ids_remapped`, plus row counts per schema/table. Printed to stdout, with `--report <path>` also as JSON. Never data values, K or offsets | – |

## Where the rules live

`App/Backend/app/core/anonymize/`: `rules_public.py`, `rules_org.py`, `rules_legacy.py` hold `table -> column -> (category, rule)` in the inventory's vocabulary. `rule_spec.py` defines and parses it; `value_transform.py` and `table_anonymizer.py` implement it; `config.py` holds the decisions:

| Constant | Decision |
| --- | --- |
| `PSEUDONYM_KEY_POLICY` | D2 key lifetime |
| `REMAP_TECHNICAL_IDS`, `REMAP_EXCLUDED_TABLES`, `NON_FK_ID_REFERENCES` | D3 (ids reassigned per run) |
| `PLZ_KEEP_DIGITS` | D4 |
| `TIMESTAMP_MODE`, `TIMESTAMP_SHIFT_MAX_DAYS`, `TIMESTAMP_SHIFT_EXCLUDED`, `TIMESTAMP_JSON_KEYS`, `PUBLIC_ORG_COLUMNS` | D5 (`shift_per_org`; `keep` / `truncate_day` only for diagnosis) |
| `K_ANONYMITY_MIN`, `NAME_LENGTH_CLASSES`, `WINNING_NUMBER_BUCKET_MAX`, `LINKAGE_MAX_UNIQUE_MATCHES` | D16 |
| `LEGACY_TABLE_POLICY` | D11 |
| `MIRROR_SOFT_DELETED_ORGS`, `MIRROR_DEMO_ORGS` | D17 |
| `PSEUDO_EMAIL_PREFIX_PER_TABLE` | draft says per-table prefix but also "same output across tables" |
| per-column rules in `rules_*.py` | D6 item names, D7 donors, D8 org name/slug, D9 push, D10 logins, D13 free text |

Not handled by the command: files (F1-F3 logo placeholders, exports, logs), creating test accounts (D10), the staging server's own secrets (F7).

## Adding a column or table

1. Add the migration as usual.
2. Add the column to the matching `rules_*.py` with a category and rule. Use `KEEP` only for data without personal reference; credentials must never be `KEEP`.
3. Mirror the same row in the inventory table (`pii-inventory/*.md`); `rules_test.py` fails on any difference.
4. For a PII column, add a recognizable `E2E-LEAK-...` value to `leak_fixture.py`; `runner_test.py` fails if a PII column has no fixture data.
5. A new table that references an organization must also be added to `org_exclusion.py` (and, if it lives in `public`, to `PUBLIC_ORG_COLUMNS`).
6. A new id reference that is not a declared foreign key must be added to `NON_FK_ID_REFERENCES`; a date column with calendar meaning to `TIMESTAMP_SHIFT_EXCLUDED`.

Without step 2 the tests `schema_audit_test.py` (live Alembic schema vs. rules) and the runtime preflight both fail.

## Safeguard tests

| Test | Guarantee |
| --- | --- |
| `runner_test.py::test_pii_columns_no_longer_contain_original_values` | every non-`KEEP` column lost its original values |
| `schema_audit_test.py` | every column of the migrated schema (default@head plus an org schema) has a rule, and vice versa |
| `runner_test.py::test_leak_values_appear_nowhere` | `E2E-LEAK` values appear in no column of any table, JSON included |
| `anonymity_test.py` | id remap keeps FK integrity (also cross-schema) and no original id survives; timestamps keep order, business days/years unchanged; k-anonymity generalization, suppression and failure path; linkage test; report holds no values |
