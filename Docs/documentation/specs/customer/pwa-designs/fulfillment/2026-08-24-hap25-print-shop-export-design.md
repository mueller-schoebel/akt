# Design: HAP-25 — Print Shop Excel Export with `claim_secret` UUIDs

**Date**: 2026-08-24
**Status**: Approved (self-approved under this session's standing autonomy authorization)
**Ticket**: HAP-25 (Story, Epic HAP-17 "Print Shop Export & Demo Mode")
**Classification**: Architectural — new schema capability (blank, customer-less winning numbers) and a new bulk-generation flow; no existing flow to modify.
**Scope note**: this ticket's code is mainline organizer-admin functionality (`app/features/membership/customer/`, `app/features/tombola/export/`), not `App/CustomerPWA`/`app/features/customer_portal/` — it's tracked on the HAP board only because HAP-22 (PWA Account Mode) needs the `claim_secret` it produces. Per explicit user instruction, this ticket still uses commit scope `pwa`. **Correction**: no `App/Frontend` UI is part of this ticket — both new endpoints are backend-only (curl/future-admin-tool reachable); an original draft of this scope note mistakenly implied a frontend change.

**Amendment (post-final-review, 2026-08-24):**

- `PUBLIC_APP_BASE_URL`'s failure mode (a wrong/default value silently producing dead QR codes on physical, already-printed tickets) was underspecified. Fixed: `export_print_shop_to_excel` now refuses to run (raising `ValidationError`, `error_code="export.public_base_url_not_configured"`) if the configured base URL still contains `localhost` outside `DEBUG`/`TESTING` config, and the variable is documented in `.env.example`.
- `count` had no upper bound in either this spec or the implementation — added a `10_000` ceiling (`error_code="winning_number.bulk_count_invalid"` also covers this case) as a fat-finger guard for a once-a-season manual action.
- The concurrent-bulk-generate race (two admins generating the same year simultaneously) is safe from a data-integrity standpoint — `uix_winning_number_year`'s real unique constraint is the backstop, not just the existence pre-check — but originally surfaced the losing request's error as a generic `winning_number.bulk_generation_failed` rather than the more informative `winning_number.bulk_already_generated`. Fixed by inspecting the `IntegrityError` for that constraint name before falling back to the generic code.
- §3's `@admin_required` was never actually applied (and, on reflection, shouldn't be) — every sibling `customer_ns` route (including the existing single-number `POST .../winning-numbers`) uses `feature_permission_required("customers")` alone, which already lets org-admins through automatically (see that decorator's own docstring) while allowing non-admin staff with an explicit `customers` grant to do bulk operations too. This spec is corrected to match the implementation, not the other way around.
- **Known follow-up risk, not fixed here**: `Customer.winning_numbers` uses `cascade="all, delete-orphan"`. Before this ticket, deleting a `Customer` discarding their `WinningNumber` bookkeeping rows was harmless. Now that a claimed `WinningNumber` carries a `claim_secret` printed as a QR code on a physical object, deleting its `Customer` hard-deletes that row and permanently breaks the printed QR code with no way to re-issue it for that calendar edition. Whichever future ticket builds an "unclaim" flow (likely HAP-22-adjacent) **must** set `winning_number.customer_id = None` directly rather than `customer.winning_numbers.remove(wn)` — the latter triggers delete-orphan and destroys the row instead of blanking it. Reconsidering whether customer deletion should null out `customer_id` instead of cascading is out of scope for this ticket but should be revisited before any customer-deletion UI is built against org data that includes claimed tickets.

## Goal (from the ticket)

Organizer admin bulk-generates N blank ticket numbers (with `claim_secret` UUIDs, no customer yet) for a year, then downloads an Excel file of `(winning_number, claim_secret, qr_code_url)` for the print shop — before any calendars are sold or customers exist.

## Why this is architectural

`WinningNumber.customer_id` is `nullable=False` today (`app/features/membership/customer/domain/models.py:122`) — every existing creation path requires an existing `Customer` first. "Blank, unclaimed ticket numbers" is a genuinely new capability: a schema change (`customer_id` nullable, new `claim_secret` column) plus a new bulk-creation flow with no existing analog to extend.

## Design

### 1. Schema changes (org-bind migration)

- `WinningNumber.customer_id` → `nullable=True` (a blank number has no customer yet).
- `WinningNumber.claim_secret` → new `UUID` column, `nullable=False`, `unique=True`, server-default `gen_random_uuid()` (Postgres's built-in UUID generator — no new dependency, matches the "UUID for print shop" need without requiring every insert path to remember to set it explicitly).

### 2. `WinningNumberBulkGenerationService` — new, `app/features/membership/customer/domain/`

`generate_blank_numbers(year: int, count: int) -> list[WinningNumber]`:

- Validates `count >= 1` (`ValidationError`, `error_code="winning_number.bulk_count_invalid"`).
- Generates numbers `1..count` for `year`. If **any** of those numbers already exist for that year (from a prior run or manual entry), raises `AlreadyExistsError` (`error_code="winning_number.bulk_already_generated"`) rather than silently skipping — this is meant to run once, before a season starts; a partial/duplicate run is far more likely to be an operator mistake than an intentional top-up.
- Inserts `count` `WinningNumber` rows with `customer_id=None`, `number` in `1..count`, `year=year` — `claim_secret` is left to the DB's server-default.
- Returns the created rows (id, number, claim_secret needed for the immediate response / to feed the export without a second query).

Mirrors `YearMetadataService.create_metadata`'s shape (validate → existence check → construct → commit → wrap `IntegrityError` in `DatabaseError`).

### 3. Route — `POST /api/customers/winning-numbers/bulk`

Body: `{"year": 2026, "count": 500}`. `@admin_required` + `@feature_permission_required("customers")` (matches every other winning-number route). Returns `{"created": 500}` — the print shop export (step 5) is a separate GET, not this response, since large `count` values would make embedding all rows here wasteful.

### 4. `export_generators.export_print_shop_list` — new function, same file as the other generators

`export_print_shop_list(winning_numbers: list[WinningNumber], year: int, org_slug: str) -> ExportFile`:

- Since AT-372 the workbook is serialized in memory (`ExportFile`: download name + bytes) and streamed by the route; it is never written to `instance/exports/`. The original design saved it there under a fixed per-year name, which let concurrent exports of different organizations overwrite each other.

- Same shape as `export_druck_layout` etc.: `Workbook()`, `gettext`-translated headers (`Gewinnnummer`, `Claim-Secret`, `QR-Code-URL`), one row per `WinningNumber`.
- `qr_code_url` is built as `f"{current_app.config['PUBLIC_APP_BASE_URL']}/kunde/{org_slug}/claim/{winning_number.claim_secret}"` — no such base-URL config exists yet (confirmed by search), so `PUBLIC_APP_BASE_URL` is added to `app/core/config/config.py` (env-overridable, defaulting to `http://localhost:5174` in dev to match the CustomerPWA's own dev server port from `App/CustomerPWA/vite.config.ts`). The `/kunde/<org_slug>/claim/<secret>` path is a new convention (not previously specified anywhere) that follows the existing `/kunde/<org_slug>` routing prefix (`customer-pwa.md` §"PWA Capabilities") — this is a URL contract for whichever future ticket builds the actual claim-landing screen in the PWA (HAP-22's territory), not something this ticket implements the receiving end of.

### 5. Route — `GET /api/exports/print-shop/<int:year>`

Mirrors `ExportSingleDrawResource`'s pattern exactly: query all `WinningNumber` rows for `year` (regardless of `customer_id`, since claimed numbers are still valid print-shop records), call the new generator, `send_file(...)`. `@feature_permission_required("reports")` (matches the sibling export routes).

## Testing

- `winning_number_bulk_generation_service_test.py`: generates N rows with sequential numbers and non-null `claim_secret`s (each unique); rejects `count < 1`; rejects a re-run that collides with existing numbers for the year.
- Route tests: bulk-generate requires admin+`customers` permission; export requires `reports` permission; export returns a valid xlsx with the right column headers and row count; end-to-end (bulk-generate then export, assert the exported file's `claim_secret` values match what was generated).

## Out of scope

- The actual claim-landing PWA screen that consumes `/kunde/<org_slug>/claim/<secret>` (HAP-22).
- QR code image generation itself — only the URL the QR code would encode is produced; rendering a scannable QR image is a print-shop-side or future concern, not mentioned in this ticket's ACs. **Since done in HAP-48**: the export now embeds a rendered QR image per row (`export/domain/qr_image.py`) next to the URL text column.
