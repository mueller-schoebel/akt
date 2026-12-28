# Specification: Localized Shipping Export & Individual Downloads

This specification outlines the design and implementation of localized shipping Excel exports (grouped by shipping method) and the frontend changes to download export files individually.

---

## 📋 Objectives & Scope

1. **Backend Enhancements:**
   - Create a new export type `shipping` which outputs an Excel file containing a sheet for each custom `delivery_method`.
   - Columns per sheet: `Item` | `Donator` | `Winning Number` | `Winner` | `Address (winner)` | `Status` | `Notes`.
   - Support dynamic i18n translation of sheet names, headers, and status strings for ALL Excel exports (including existing ones: Türchen-Liste, Ordnungsamt-vorher, Ordnungsamt-Nacher, Druck-Layout) based on request locale (accept-language or query param `?lang=...`).
   - Implement `GET /api/exports/draws/<int:year>/types` to retrieve a list of available files with their translated names.
   - Implement `GET /api/exports/draws/<int:year>/<string:export_type>` to download a single file.
2. **Frontend Enhancements:**
   - Modify `ExportButton` to display a dropdown list of available individual export files (fetched dynamically) plus a "Download All (ZIP)" option.
   - Leverage Axios to download files as blobs, passing the current active UI language to the backend.

---

## 🛠️ Detailed Tasks & Status

### Phase 1: Backend Export Generation & Internationalization

- [ ] **Task 1.1:** Add standard Excel headers, sheet titles, and total rows translation keys to Python code.
- [ ] **Task 1.2:** Implement `export_shipping_list(assignments, out_dir, year)` inside `export_generators.py` to group assignments by `delivery_method` (filtering out null `winning_number`) and write translated sheets.
- [ ] **Task 1.3:** Update `translations/de/LC_MESSAGES/messages.po` with German translations for the new strings and compile translation files via `pybabel compile`.

### Phase 2: REST API Extensions

- [ ] **Task 2.1:** Support locale selection via `?lang=` query parameters in `get_locale()` in `babel.py`.
- [ ] **Task 2.2:** Add `GET /api/exports/draws/<int:year>/types` endpoint in `exports` namespace.
- [ ] **Task 2.3:** Add `GET /api/exports/draws/<int:year>/<string:export_type>` endpoint to generate and download a single file directly.

### Phase 3: Frontend Dropdown & Individual Downloads

- [ ] **Task 3.1:** Add new exports endpoints in `api.ts` constants.
- [ ] **Task 3.2:** Add API methods in `exportService.ts` to fetch export types and download a specific file.
- [ ] **Task 3.3:** Refactor `ExportButton.tsx` to use an Ant Design `Dropdown` displaying individual files and loading states, utilizing the current language from `i18n.language`.

---

## 🔍 Verification Plan

### Automated Checks

- Add unit tests in `test_services.py` and `test_routes.py` verifying the new endpoint and file generation.
- Run `make lint` to verify both frontend and backend are clean.

### Manual Verification

- Log in, complete a draw, click the export dropdown, and verify files can be downloaded individually.
- Verify the shipping Excel file contains sheets named after delivery methods and has localized columns for English/German.
