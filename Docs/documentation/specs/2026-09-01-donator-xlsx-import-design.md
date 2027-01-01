# Donator/Item Excel Import — Design Spec

Date: 2026-09-01
Status: Approved (brainstorming), pending implementation plan

## Problem

An organization admin needs to bulk-import prize donors ("Firma") and their
donated prizes ("Item") into a brand-new org from an externally-maintained
Excel workbook (`example/output.xlsx`). The workbook is messy: columns don't
map 1:1 to our schema, some numeric fields are missing or non-numeric, the
same donor can appear across multiple rows with repeated or conflicting
metadata, and the "value" column is a *total* value rather than a per-unit
price. The feature must be usable directly in production, gated by a
SuperAdmin-controlled flag so it can be disabled outside of active import
windows.

## Non-goals

- Importing the `Customer` (raffle ticket-holder) entity — this workbook has
  no ticket-holder data.
- Importing any sheet other than `"2026"` (the `ASP Packages`, `raus`,
  `Packages`, `Erklärungen Sets` sheets are out of scope for this pass).
- Automatic re-import / diffing against previously-imported data — each
  import is a one-shot create operation into a fresh org.
- Per-organization feature flag scoping — the flag is global. (Superseded by
  #48: single organizations can override it, see
  [Feature rollout](../strategy/process/workflows/feature-rollout.md).)

## Source data shape

Sheet `"2026"`, header row 1, 244 data rows (of 255 body rows; trailing rows
include a non-data "Gesamt" summary row and a couple of placeholder rows like
"Anzahl besprechen").

| Col | Header | Target | Notes |
|---|---|---|---|
| A | Firma | `Donator.name` | Required. Repeats across multiple item rows for the same donor. |
| B | da? | `Donator.notes` | Free-text status, not boolean: "ja", "digital", "Gästeliste", "kommt 11-26", "vor Ort", "da? (A-prüfen)", etc. |
| C | Ansprechpartner | `Donator.notes` | Contact person name. |
| D | E-Mail | `Donator.email` | |
| E | Anzahl | `Item.quantity` | 3/244 rows non-numeric (incl. the "Gesamt" footer row and "Anzahl besprechen"). |
| F | *(no header)* | `Item.name` | Column has no header text but holds the short prize name/type ("Buch", "Gutschein acama Hotel+Hostel", "Malbuch..."). Confirmed via merged-cell inspection — not a rendering artifact. |
| G | Notizen | `Item.notes` | Longer free-text description. |
| H | Homepage | `Donator.notes` | |
| I | Wert | `Item.unit_price` | **Total** value for the row; divide by `Anzahl` to get per-unit price. 44/244 rows (~18%) have no value at all — common, not an edge case. |
| J | Info | (ignored) | Always empty in the source data. |
| K | min. Tag | `Item.raffle_start_day` | Default 1 when blank. |
| L | max. Tag | `Item.raffle_end_day` | Default 24 when blank. |
| M | Logo | `Donator.notes` | Mixed content: "x" markers and free text like "angef. 22.06.". |
| N | Gutschein gültig bis | `Donator.notes` | Mixed types: free text ("3 Jahre") and dates. |
| O | Neu 2026 | `Donator.notes` | "x" marker, occasional free text. |

## Schema changes

`Donator` (`App/Backend/app/features/membership/donator/domain/models.py`)
gains a `notes` column (`Text`, nullable), on the existing `org` Alembic
bind. This is a real, user-facing field — exposed in the Donator
create/edit form and detail view in the frontend, not just an import
artifact.

No new table is needed for the feature flag: `AppSetting`
(`App/Backend/app/features/membership/organization/domain/app_setting_model.py`)
already provides a global (non-`org`-bind) key/value store with
`get_bool`/`set_bool` helpers, used today for `demo_feature_enabled`. The
import flag reuses it under a new key, `xlsx_import_enabled` (default
`False`).

Both changes ship in one Alembic migration (mixed org-bind column add +
reuse of the existing global table — see
`ac68335d781d_add_organization_is_demo_app_settings_.py` for the precedent
of touching both binds in one revision).

## Backend

**Feature flag endpoint** — new resource in the existing
`settings_ns` (`App/Backend/app/features/membership/organization/api/routes.py`),
copying the `DemoFeatureSetting` GET/PUT shape exactly:

```
GET/PUT /api/admin/settings/xlsx-import   (@super_admin_required)
```

**Import endpoints** — new feature package
`App/Backend/app/features/tombola/donator_import/` (mirrors the structure of
sibling `tombola` features: `api/routes.py`, `domain/xlsx_parser.py`,
`domain/import_service.py`, schemas):

```
GET  /api/donators/import/status    (feature_permission_required("donors"))
POST /api/donators/import/preview   (@admin_required)
POST /api/donators/import/commit    (@admin_required)
```

`status` returns `{"enabled": bool}` and exists purely so an org-admin can
decide whether to render the import button. It deliberately does *not* use
`@super_admin_required`: the Super-Admin toggle at
`GET/PUT /api/admin/settings/xlsx-import` 403s every org-admin JWT, so
reading the flag through it would keep the button permanently hidden. It
mirrors `GET /api/demo/status` (AT-152) and is never an enforcement point —
preview/commit re-check the flag themselves.

`preview` additionally rejects non-`.xlsx` filenames and uploads larger than
10 MB (`MAX_UPLOAD_BYTES`) with `import.invalid_file`, before any parsing —
an xlsx is a zip archive, so an unbounded read is a decompression-bomb
vector.

Both endpoints re-check `AppSetting.get_bool("xlsx_import_enabled")`
server-side regardless of what the frontend shows — a disabled flag must
fail closed even if the UI is stale, with `error_code:
"import.feature_disabled"`.

`preview`:

- Accepts a multipart `.xlsx` upload.
- Parses sheet `"2026"` with `openpyxl` (already a dependency).
- Applies the column mapping above, the missing-value fallback, the
  donor-notes aggregation, and the merge rule (below).
- Returns a JSON list of draft Donator+Item groups — no DB writes. Each
  draft item carries flags (`value_missing`, `quantity_missing`, `merged`)
  so the frontend can badge it.

`commit`:

- Accepts the (possibly admin-edited/deselected) list of drafts from
  `preview` plus a target `year`.
- Writes `Donator` + `Item` rows in a single DB transaction.

**Missing-value fallback:** when `Anzahl` or `Wert` isn't a parseable
number, `quantity` defaults to `1` and `unit_price` to `0`; the original
raw text is appended to `Item.notes` (e.g. `Anzahl unbekannt: 'Anzahl
besprechen'`). The row is still included in the preview — nothing is
silently dropped. Rows that are pure artifacts of the spreadsheet (e.g. the
"Gesamt" footer row) are left for the admin to deselect in the preview UI
rather than filtered by a hardcoded heuristic, since a name-based blacklist
would be brittle against future workbook variations.

**Merge rule:** rows are merged into a single `Item` when they share the
same `Donator.name` **and** the same `Item.name` (column F) **and** the
same computed `unit_price`; `quantity` is summed across merged rows.
Donor-level fields (B/C/H/M/N/O) are aggregated per donor across *all* of
that donor's rows: distinct values are joined with `;` into
`Donator.notes` (e.g. `Ansprechpartner: Elke; Kontakt: Max Schönleber`).

**Error codes** (added to both locale files):

- `import.feature_disabled`
- `import.invalid_file` (wrong extension/corrupt workbook)
- `import.sheet_not_found` (sheet `"2026"` missing)
- `import.parse_error` (generic parse failure with details in logs, not shown raw to the user)

## Frontend

- **SuperAdmin panel**: a new toggle "Excel-Import aktiviert" alongside the
  existing demo-feature toggle in `SuperAdminScreen`, backed by the new
  settings endpoint.
- **Donator screen**: a new "Aus Excel importieren" button, visible only
  when the flag is enabled (fetched once on mount) and the user is an org
  admin. Opens a modal:
  1. File upload (Ant Design `Upload`, drag-and-drop) + target-year select.
  2. "Vorschau" button → calls `preview`, renders a table of draft rows,
     each with a checkbox (default checked), badges for missing-value /
     merged rows, and the computed unit price.
  3. Admin can deselect rows, then "Importieren" → calls `commit` with the
     remaining selection → success message → Donator list (`EntityList`)
     refreshes.
- `Donator.notes` becomes a normal field in the existing Donator
  create/edit form and detail view (not import-only).
- All new user-facing strings and `errors.import.*` keys added to both
  `shared.de.json` and `shared.en.json`.

## Testing

- Backend: parser unit tests using `example/output.xlsx` as a fixture,
  covering the merge rule, missing-value fallback, and donor-notes
  aggregation, per `superpowers:test-driven-development`. Service/route
  tests for `preview`/`commit`, including the flag-disabled 403 path, using
  the co-located `<name>_test.py` convention.
- Frontend: integration tests for the upload modal flow (MSW-mocked
  `preview`/`commit`), following existing `EntityList`/spinner-sync test
  conventions from `.agents/AGENTS.md`.

## Open items deliberately deferred

- Whether future years' imports need a sheet-name picker (only `"2026"` is
  wired up now — revisit if the org needs to re-run this for a later year
  from a workbook with a differently-named sheet).
