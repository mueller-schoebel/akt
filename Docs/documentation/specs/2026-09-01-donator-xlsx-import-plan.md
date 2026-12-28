# Donator/Item Excel Import Implementation Plan

<!-- MAX_LINES_IGNORE: task-by-task implementation ledger, kept as one file for traceability -->

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let an org-admin bulk-import prize donors and their donated items from an uploaded `.xlsx` workbook, with a preview-before-commit step, gated by a global SuperAdmin-controlled feature flag.

**Architecture:** A pure, dependency-free parser module turns a workbook into draft Donator+Item DTOs (mergeable, with fallback flags). A thin service layer wraps it plus the existing `DonatorService`/`ItemService` for the actual writes. Two new endpoints (`preview`, `commit`) sit behind both a `feature_permission_required("donors")` check and a runtime `AppSetting` flag check. The flag itself is exposed through a new Super-Admin settings endpoint that mirrors the existing `demo-feature` one exactly. Frontend mirrors this: an upload modal calls `preview`, renders an editable/deselectable draft table, then calls `commit`.

**Tech Stack:** Flask-RESTX, SQLAlchemy 2, Alembic, `openpyxl` (already a backend dependency), React 19, Ant Design 5 (`Upload`, `Table`, `Modal`, `Switch`), Vitest + MSW.

**Spec:** `Docs/documentation/specs/2026-09-01-donator-xlsx-import-design.md`

## Global Constraints

- Only sheet `"2026"` is parsed; other sheets in the workbook are ignored (spec: Non-goals).
- Column mapping is fixed and positional-by-header-name, except column F (no header) which is read positionally as the item name (spec: Source data shape table).
- Missing/non-numeric `Anzahl`/`Wert`: `quantity=1`, `unit_price=0`, raw text appended to `Item.notes` — never dropped silently (spec: Missing-value fallback).
- Merge key: same `Donator.name` + same `Item.name` (column F) + same computed `unit_price`; quantities summed (spec: Merge rule).
- Donor-level fields (B/C/H/M/N/O) aggregate per donor across all their rows; distinct values joined with `"; "` into `Donator.notes` (spec: Merge rule).
- Both `preview` and `commit` re-check `AppSetting.get_bool("xlsx_import_enabled", default=False)` server-side — the frontend hiding the button is not the enforcement point (spec: Backend).
- Every raised domain exception passes an explicit `error_code` (per `.agents/AGENTS.md` §5); every new one gets a `errors.<code>` entry in both `shared.de.json` and `shared.en.json`.
- New components live in their own folder + `index.ts` (`.agents/AGENTS.md` §6); backend tests are co-located `<name>_test.py`, never a `tests/` directory.
- The real workbook (`example/output.xlsx`) is gitignored and contains real donor business data — it is a local dev aid only, **never** a committed test fixture. All automated tests build a small synthetic `.xlsx` in-memory/on the fly instead.

---

## File Structure

**Backend — new files:**

- `App/Backend/app/features/tombola/donator_import/__init__.py`
- `App/Backend/app/features/tombola/donator_import/domain/__init__.py`
- `App/Backend/app/features/tombola/donator_import/domain/xlsx_parser.py` — pure parsing: workbook → list of draft donor groups. No Flask/DB imports.
- `App/Backend/app/features/tombola/donator_import/domain/xlsx_parser_test.py`
- `App/Backend/app/features/tombola/donator_import/domain/import_service.py` — orchestrates parser output into `DonatorService`/`ItemService` calls.
- `App/Backend/app/features/tombola/donator_import/domain/import_service_test.py`
- `App/Backend/app/features/tombola/donator_import/api/__init__.py`
- `App/Backend/app/features/tombola/donator_import/api/api_models.py` — Flask-RESTX response models for preview/commit.
- `App/Backend/app/features/tombola/donator_import/api/routes.py` — `POST /preview`, `POST /commit`.
- `App/Backend/app/features/tombola/donator_import/api/routes_test.py`

**Backend — modified files:**

- `App/Backend/app/features/membership/donator/domain/models.py` — add `notes` column.
- `App/Backend/app/features/membership/donator/domain/services.py` — accept/return `notes` in create/update.
- `App/Backend/app/features/membership/donator/api/api_models.py` — add `notes` field to `donator_base`/`donator_update`.
- `App/Backend/app/features/membership/donator/api/routes_test.py` — extend create/update assertions to cover `notes`.
- `App/Backend/app/features/membership/organization/api/routes.py` — add `XlsxImportFeatureSetting` resource next to `DemoFeatureSetting`.
- `App/Backend/app/features/membership/organization/api/routes_test.py` — extend with GET/PUT tests for the new setting.
- `App/Backend/app/core/config/app_factory_helpers.py` — register `donator_import_ns`.
- New Alembic migration under `App/Backend/migrations/versions/`.

**Frontend — new files:**

- `App/Frontend/src/shared/services/donatorImport/donatorImportService/donatorImportService.ts` (+ `index.ts`)
- `App/Frontend/src/shared/types/donatorImport.ts`
- `App/Frontend/src/screens/DonatorManagementScreen/components/ImportDonatorsModal/ImportDonatorsModal.tsx` (+ `index.ts`)
- `App/Frontend/src/screens/DonatorManagementScreen/components/ImportDonatorsModal/ImportDonatorsModal.test.tsx`
- `App/Frontend/src/screens/SuperAdminScreen/components/OrganizationList/useXlsxImportFeatureToggle.ts`

**Frontend — modified files:**

- `App/Frontend/src/shared/types/donator.ts` — add `notes` to `Donator`/`DonatorFormData`.
- `App/Frontend/src/screens/DonatorManagementScreen/components/DonatorForm/DonatorForm.tsx` — add notes field.
- `App/Frontend/src/screens/DonatorManagementScreen/components/DonatorList/DonatorList.tsx` — render the import button/modal, flag-gated.
- `App/Frontend/src/shared/services/organization/appSettingService/appSettingService.ts` — add xlsx-import getters/setters.
- `App/Frontend/src/shared/constants/api.ts` — add `APP_SETTINGS_XLSX_IMPORT`, `DONATOR_IMPORT_PREVIEW`, `DONATOR_IMPORT_COMMIT`.
- `App/Frontend/src/screens/SuperAdminScreen/components/OrganizationList/OrganizationList.tsx` — render a second `Switch` next to the demo-feature one.
- `App/Frontend/src/shared/i18n/locales/shared.de.json`, `shared.en.json` — new `donators.import.*`, `organizations.xlsx_import.*`, `errors.import.*` keys.

---

### Task 1: Donator gains a `notes` field (model, service, schema, migration)

**Files:**

- Modify: `App/Backend/app/features/membership/donator/domain/models.py`
- Modify: `App/Backend/app/features/membership/donator/domain/services.py`
- Modify: `App/Backend/app/features/membership/donator/api/api_models.py`
- Modify: `App/Backend/app/features/membership/donator/api/routes_test.py`
- Create: `App/Backend/migrations/versions/<new>_add_donator_notes.py`

**Interfaces:**

- Produces: `Donator.notes: str | None`; `DonatorService.create_donator(..., notes: str | None = None)`; `DonatorService.update_donator(..., notes: str | None = None)` — the import service (Task 4) calls these directly.

- [ ] **Step 1: Add the `notes` column to the model**

In `App/Backend/app/features/membership/donator/domain/models.py`, add to the `Donator` class (after `email`, before `created_at`):

```python
    notes = db.Column(db.Text, nullable=True)
```

Add `notes: Notes about the donator (optional).` to the class docstring's `Attributes:` list, and add `"notes": self.notes,` to `to_dict()` (after `"email": self.email,`).

- [ ] **Step 2: Update `DonatorService` to accept `notes`**

In `App/Backend/app/features/membership/donator/domain/services.py`, add `notes: str | None = None` as the last parameter to both `create_donator` and `update_donator`, pass it into `Donator(...)` in `create_donator`, and add:

```python
        if notes is not None:
            donator.notes = notes
```

to `update_donator`, alongside the other `if x is not None:` blocks.

- [ ] **Step 3: Add `notes` to the API schema**

In `App/Backend/app/features/membership/donator/api/api_models.py`, add to both `donator_base` and `donator_update`:

```python
        "notes": fields.String(
            required=False, description="Notes about the donator", max_length=2000
        ),
```

- [ ] **Step 4: Extend the existing create/update tests**

In `App/Backend/app/features/membership/donator/api/routes_test.py`, extend `test_create_donator`'s payload with `"notes": "Ansprechpartner: Elke"` and add `assert data["notes"] == "Ansprechpartner: Elke"`.

- [ ] **Step 5: Generate and review the migration**

```bash
cd App/Backend
flask db migrate -m "add donator notes column"
```

Open the generated file under `migrations/versions/`. It should contain roughly:

```python
def upgrade():
    with op.batch_alter_table('donators', schema=None) as batch_op:
        batch_op.add_column(sa.Column('notes', sa.Text(), nullable=True))


def downgrade():
    with op.batch_alter_table('donators', schema=None) as batch_op:
        batch_op.drop_column('notes')
```

If autogenerate picked up unrelated diffs, trim the migration down to just this column change — commit only what this task touches.

- [ ] **Step 6: Apply the migration to the test DB and run the donator test suite**

```bash
cd App/Backend
flask db upgrade
pytest app/features/membership/donator -v
```

Expected: all donator tests pass, including the extended `test_create_donator`.

- [ ] **Step 7: Commit**

```bash
git add App/Backend/app/features/membership/donator App/Backend/migrations/versions
git commit -m "feat(db): add notes field to Donator"
```

---

### Task 2: Frontend — Donator `notes` field in form, type, and list

**Files:**

- Modify: `App/Frontend/src/shared/types/donator.ts`
- Modify: `App/Frontend/src/screens/DonatorManagementScreen/components/DonatorForm/DonatorForm.tsx`
- Modify: `App/Frontend/src/shared/i18n/locales/shared.de.json`, `shared.en.json`

**Interfaces:**

- Consumes: `Donator.notes` (Task 1's API response already includes it once the backend ships).
- Produces: `Donator.notes: string | null`, `DonatorFormData.notes?: string` — Task 9/10's import preview reuses this same `Donator` type for its draft rows.

- [ ] **Step 1: Add `notes` to the frontend types**

In `App/Frontend/src/shared/types/donator.ts`, add to `Donator` (after `email`):

```typescript
  notes?: string | null
```

and to `DonatorFormData` (after `email`):

```typescript
  notes?: string
```

- [ ] **Step 2: Add the locale strings**

In `App/Frontend/src/shared/i18n/locales/shared.de.json`, inside `donators.form`, add (after `email_max`):

```json
    "notes_label": "Notizen (optional)",
    "notes_placeholder": "Interne Notizen zu diesem Spender",
    "notes_max": "Maximal 2000 Zeichen",
```

In `shared.en.json`, inside `donators.form`, add the matching English keys in the same position:

```json
    "notes_label": "Notes (optional)",
    "notes_placeholder": "Internal notes about this donator",
    "notes_max": "Maximum 2000 characters",
```

- [ ] **Step 3: Add the form field**

In `App/Frontend/src/screens/DonatorManagementScreen/components/DonatorForm/DonatorForm.tsx`, add `notes: donator.notes || ''` to the `form.setFieldsValue` call in the `useEffect`, and add a new `Form.Item` after the email field, before `FormActionButtons`:

```tsx
      <Form.Item
        label={t('donators.form.notes_label')}
        name="notes"
        rules={[{ max: 2000, message: t('donators.form.notes_max') }]}
      >
        <Input.TextArea placeholder={t('donators.form.notes_placeholder')} rows={3} />
      </Form.Item>
```

Add `TextArea` via `const { TextArea } = Input` is unnecessary since `Input.TextArea` is used directly — no new import needed (`Input` is already imported).

- [ ] **Step 4: Run the existing DonatorForm/DonatorList frontend tests**

```bash
cd App/Frontend
npx vitest run src/screens/DonatorManagementScreen
```

Expected: all existing tests still pass (no test yet asserts on `notes` specifically — that's fine, this step only guards against a regression).

- [ ] **Step 5: Commit**

```bash
git add App/Frontend/src/shared/types/donator.ts App/Frontend/src/screens/DonatorManagementScreen/components/DonatorForm App/Frontend/src/shared/i18n/locales
git commit -m "feat: add donator notes field to frontend form"
```

---

### Task 3: Backend — global `xlsx_import_enabled` setting endpoint

**Files:**

- Modify: `App/Backend/app/features/membership/organization/api/routes.py`
- Modify: `App/Backend/app/features/membership/organization/api/routes_test.py`

**Interfaces:**

- Produces: `GET/PUT /api/admin/settings/xlsx-import` → `{"xlsx_import_enabled": bool}`. Task 5's import routes read the same underlying key via `AppSetting.get_bool("xlsx_import_enabled", default=False)`.

- [ ] **Step 1: Add the resource**

In `App/Backend/app/features/membership/organization/api/routes.py`, directly below the existing `DemoFeatureSetting` class, add:

```python
@settings_ns.route("/xlsx-import")
class XlsxImportFeatureSetting(Resource):
    """Get and set the Excel donator-import feature toggle (Super Admin only)."""

    @settings_ns.doc("get_xlsx_import_setting", security="jwt")
    @settings_ns.response(200, "Xlsx import setting retrieved")
    @settings_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def get(self):
        """Get the current xlsx-import toggle state.

        Returns the value of the ``xlsx_import_enabled`` app setting,
        defaulting to ``False`` if never explicitly set.
        """
        xlsx_import_enabled = AppSetting.get_bool("xlsx_import_enabled", default=False)
        return {"xlsx_import_enabled": xlsx_import_enabled}, 200

    @settings_ns.doc("put_xlsx_import_setting", security="jwt")
    @settings_ns.expect({"enabled": {"type": "boolean"}})
    @settings_ns.response(200, "Xlsx import setting updated")
    @settings_ns.response(400, "Validation error", error_model)
    @settings_ns.response(403, "Super admin access required", error_model)
    @super_admin_required
    def put(self):
        """Set the xlsx-import toggle state.

        Accepts a JSON body with an ``enabled`` boolean field, updates
        the ``xlsx_import_enabled`` app setting, and returns the new value.
        """
        data = settings_ns.payload or {}
        if "enabled" not in data or not isinstance(data["enabled"], bool):
            raise ValidationError("'enabled' must be a boolean", error_code="xlsx_import.enabled_field_invalid")  # noqa: TRY003
        enabled = data["enabled"]
        AppSetting.set_bool("xlsx_import_enabled", enabled)
        return {"xlsx_import_enabled": enabled}, 200
```

No new imports are needed — `AppSetting`, `ValidationError`, and `super_admin_required` are already imported in this file for `DemoFeatureSetting`.

- [ ] **Step 2: Write the tests**

In `App/Backend/app/features/membership/organization/api/routes_test.py`, add a new test class mirroring the demo-feature one (find `class TestDemoFeatureSetting` or equivalent — use its exact structure):

```python
class TestXlsxImportFeatureSetting:
    """Test cases for GET/PUT /api/admin/settings/xlsx-import."""

    def test_get_default_is_false(self, client, super_admin_auth_headers):
        """GET returns 200 with xlsx_import_enabled=False when unset."""
        response = client.get(
            "/api/admin/settings/xlsx-import",
            headers=super_admin_auth_headers,
        )

        assert response.status_code == 200
        data = response.get_json()
        assert data["xlsx_import_enabled"] is False

    def test_get_after_put_reflects_new_value(self, client, super_admin_auth_headers):
        """After PUT sets enabled=True, GET returns True."""
        put_response = client.put(
            "/api/admin/settings/xlsx-import",
            json={"enabled": True},
            headers=super_admin_auth_headers,
        )
        assert put_response.status_code == 200
        assert put_response.get_json()["xlsx_import_enabled"] is True

        get_response = client.get(
            "/api/admin/settings/xlsx-import",
            headers=super_admin_auth_headers,
        )
        assert get_response.status_code == 200
        assert get_response.get_json()["xlsx_import_enabled"] is True

    def test_put_rejects_missing_enabled_field(self, client, super_admin_auth_headers):
        """PUT without an 'enabled' field returns 400 with the matching error_code."""
        response = client.put(
            "/api/admin/settings/xlsx-import",
            json={},
            headers=super_admin_auth_headers,
        )
        assert response.status_code == 400
        assert response.get_json()["error_code"] == "xlsx_import.enabled_field_invalid"

    def test_get_non_super_admin_gets_403(self, client, admin_auth_headers):
        """A regular org-admin User token gets 403 on GET."""
        response = client.get(
            "/api/admin/settings/xlsx-import",
            headers=admin_auth_headers,
        )
        assert response.status_code == 403
        assert response.get_json()["error_code"] == "auth.super_admin_required"
```

- [ ] **Step 3: Run the tests**

```bash
cd App/Backend
pytest app/features/membership/organization/api/routes_test.py -k XlsxImport -v
```

Expected: 4 passed.

- [ ] **Step 4: Commit**

```bash
git add App/Backend/app/features/membership/organization/api/routes.py App/Backend/app/features/membership/organization/api/routes_test.py
git commit -m "feat: add super-admin toggle for xlsx import feature"
```

---

### Task 4: Backend — xlsx parser (pure, tested module)

**Files:**

- Create: `App/Backend/app/features/tombola/donator_import/__init__.py` (empty)
- Create: `App/Backend/app/features/tombola/donator_import/domain/__init__.py` (empty)
- Create: `App/Backend/app/features/tombola/donator_import/domain/xlsx_parser.py`
- Create: `App/Backend/app/features/tombola/donator_import/domain/xlsx_parser_test.py`

**Interfaces:**

- Produces: `parse_donator_sheet(workbook: openpyxl.Workbook, sheet_name: str = "2026") -> ParsedImport`, where `ParsedImport` is a dataclass holding `donors: list[DraftDonator]`; `DraftDonator` holds `name: str`, `email: str | None`, `notes: str | None`, `items: list[DraftItem]`; `DraftItem` holds `name: str`, `quantity: int`, `unit_price: float`, `notes: str`, `raffle_start_day: int`, `raffle_end_day: int`, `value_missing: bool`, `quantity_missing: bool`, `merged_row_count: int`. Task 5's `import_service.py` consumes exactly these types.
- Raises: `SheetNotFoundError(sheet_name: str)` (a plain `Exception` subclass defined in this module — the Flask-level `error_code` translation happens in Task 6's routes, this module has no Flask dependency).

- [ ] **Step 1: Write the failing tests**

Create `App/Backend/app/features/tombola/donator_import/domain/xlsx_parser_test.py`:

```python
"""Tests for the donator-import xlsx parser.

Builds small synthetic workbooks in-memory rather than depending on any
real donor data file — the real workbook this feature was built for
(example/output.xlsx) is gitignored and contains real business data, so
it must never become a committed test fixture.
"""

import openpyxl
import pytest

from app.features.tombola.donator_import.domain.xlsx_parser import (
    SheetNotFoundError,
    parse_donator_sheet,
)

HEADER_ROW = [
    "Firma", "da?", "Ansprech\npartner", "E-Mail", "Anzahl", None, "Notizen",
    "Homepage", "Wert", "Info", "min. Tag", "max. Tag", "Logo",
    "Gutschein gültig bis", "Neu 2026",
]


def _make_workbook(sheet_name: str, rows: list[tuple]) -> openpyxl.Workbook:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name
    ws.append(HEADER_ROW)
    for row in rows:
        ws.append(row)
    return wb


def test_missing_sheet_raises_sheet_not_found_error():
    wb = _make_workbook("not-2026", [])
    with pytest.raises(SheetNotFoundError):
        parse_donator_sheet(wb, sheet_name="2026")


def test_simple_row_maps_to_one_donor_and_one_item():
    wb = _make_workbook(
        "2026",
        [("Firma 1", "ja", "Elke", "elke@example.com", 5, "Buch", "Ein Buch", None, 50, None, None, None, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert len(result.donors) == 1
    donor = result.donors[0]
    assert donor.name == "Firma 1"
    assert donor.email == "elke@example.com"
    assert len(donor.items) == 1
    item = donor.items[0]
    assert item.name == "Buch"
    assert item.quantity == 5
    assert item.unit_price == 10.0  # 50 / 5
    assert item.raffle_start_day == 1
    assert item.raffle_end_day == 24
    assert item.value_missing is False
    assert item.quantity_missing is False


def test_missing_value_falls_back_and_flags_the_item():
    wb = _make_workbook(
        "2026",
        [("Firma 2", None, None, None, 2, "Gutschein", "Ein Gutschein", None, None, None, None, None, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    item = result.donors[0].items[0]
    assert item.unit_price == 0.0
    assert item.value_missing is True
    assert "Wert unbekannt" in item.notes


def test_missing_quantity_falls_back_and_flags_the_item():
    wb = _make_workbook(
        "2026",
        [("Firma 3", None, None, None, "Anzahl besprechen", "Sache", "Notiz", None, 100, None, None, None, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    item = result.donors[0].items[0]
    assert item.quantity == 1
    assert item.quantity_missing is True
    assert "Anzahl unbekannt: 'Anzahl besprechen'" in item.notes


def test_same_donor_same_item_name_same_unit_price_merges_and_sums_quantity():
    wb = _make_workbook(
        "2026",
        [
            ("Firma 4", None, None, None, 2, "Tasse", "Notiz A", None, 20, None, None, None, None, None, None),
            ("Firma 4", None, None, None, 3, "Tasse", "Notiz B", None, 30, None, None, None, None, None, None),
        ],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert len(result.donors) == 1
    assert len(result.donors[0].items) == 1
    item = result.donors[0].items[0]
    assert item.quantity == 5  # 2 + 3
    assert item.unit_price == 10.0  # both rows compute to 10.0/unit
    assert item.merged_row_count == 2


def test_different_unit_price_does_not_merge():
    wb = _make_workbook(
        "2026",
        [
            ("Firma 5", None, None, None, 1, "Tasse", "Notiz A", None, 10, None, None, None, None, None, None),
            ("Firma 5", None, None, None, 1, "Tasse", "Notiz B", None, 20, None, None, None, None, None, None),
        ],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert len(result.donors[0].items) == 2


def test_donor_level_fields_aggregate_across_rows_with_distinct_values_joined():
    wb = _make_workbook(
        "2026",
        [
            ("Firma 6", "ja", "Elke", None, 1, "Buch", "Notiz A", "www.a.de", 10, None, None, None, None, None, None),
            ("Firma 6", "ja", "Max", None, 1, "Tasse", "Notiz B", "www.a.de", 10, None, None, None, None, None, None),
        ],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert len(result.donors) == 1
    notes = result.donors[0].notes
    assert "Elke" in notes
    assert "Max" in notes
    # Homepage is identical across both rows — must appear only once, not duplicated.
    assert notes.count("www.a.de") == 1


def test_day_range_columns_map_to_raffle_start_and_end_day():
    wb = _make_workbook(
        "2026",
        [("Firma 7", None, None, None, 1, "Sache", "Notiz", None, 10, None, 5, 8, None, None, None)],
    )
    result = parse_donator_sheet(wb, sheet_name="2026")

    item = result.donors[0].items[0]
    assert item.raffle_start_day == 5
    assert item.raffle_end_day == 8


def test_row_with_only_firma_and_nothing_else_is_still_included():
    """A footer/summary-style row (like a real 'Gesamt' row) is parsed like any
    other row — filtering it out is a preview-UI concern (deselect), not the
    parser's job (spec: rows are never hard-filtered by a name heuristic)."""
    wb = _make_workbook("2026", [("Gesamt", None, None, None, None, None, None, None, None, None, None, None, None, None, None)])
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert len(result.donors) == 1
    assert result.donors[0].name == "Gesamt"
    assert result.donors[0].items[0].quantity == 1
    assert result.donors[0].items[0].quantity_missing is True


def test_row_with_no_firma_is_skipped():
    wb = _make_workbook("2026", [(None, None, None, None, 1, "x", "y", None, 10, None, None, None, None, None, None)])
    result = parse_donator_sheet(wb, sheet_name="2026")

    assert result.donors == []
```

- [ ] **Step 2: Run the tests to verify they fail**

```bash
cd App/Backend
pytest app/features/tombola/donator_import/domain/xlsx_parser_test.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.features.tombola.donator_import'`.

- [ ] **Step 3: Create the package `__init__.py` files**

```bash
touch App/Backend/app/features/tombola/donator_import/__init__.py
touch App/Backend/app/features/tombola/donator_import/domain/__init__.py
```

- [ ] **Step 4: Implement the parser**

Create `App/Backend/app/features/tombola/donator_import/domain/xlsx_parser.py`:

```python
"""Parses the donor/prize workbook format used for the Excel donator import.

Pure and Flask/DB-free by design — this module only turns an already-opened
openpyxl Workbook into in-memory draft data. See
Docs/documentation/specs/2026-09-01-donator-xlsx-import-design.md for the
full column mapping and the rationale behind each fallback rule.
"""

from dataclasses import dataclass, field
from numbers import Number

import openpyxl

# Column indices (0-based) into each data row, matching the fixed header
# layout of the "2026" sheet. Column F (index 5) has no header text in the
# source workbook — confirmed not a rendering artifact (no merged cells) —
# and holds the item's short name.
COL_FIRMA = 0
COL_STATUS = 1
COL_CONTACT = 2
COL_EMAIL = 3
COL_ANZAHL = 4
COL_ITEM_NAME = 5
COL_NOTIZEN = 6
COL_HOMEPAGE = 7
COL_WERT = 8
COL_MIN_TAG = 10
COL_MAX_TAG = 11
COL_LOGO = 12
COL_GUTSCHEIN_BIS = 13
COL_NEU = 14

DEFAULT_RAFFLE_START_DAY = 1
DEFAULT_RAFFLE_END_DAY = 24


class SheetNotFoundError(Exception):
    """Raised when the requested sheet name isn't present in the workbook."""

    def __init__(self, sheet_name: str):
        self.sheet_name = sheet_name
        super().__init__(f"Sheet {sheet_name!r} not found in workbook")


@dataclass
class DraftItem:
    """A single item (prize) draft parsed from one or more merged rows."""

    name: str
    quantity: int
    unit_price: float
    notes: str
    raffle_start_day: int = DEFAULT_RAFFLE_START_DAY
    raffle_end_day: int = DEFAULT_RAFFLE_END_DAY
    value_missing: bool = False
    quantity_missing: bool = False
    merged_row_count: int = 1


@dataclass
class DraftDonator:
    """A single donor draft, aggregated across all of its rows."""

    name: str
    email: str | None
    notes: str | None
    items: list[DraftItem] = field(default_factory=list)


@dataclass
class ParsedImport:
    """The full parse result for one sheet."""

    donors: list[DraftDonator] = field(default_factory=list)


def _to_number(value: object) -> float | None:
    """Return value as a float if it's a real number, else None."""
    if isinstance(value, Number):
        return float(value)
    return None


def _cell_text(value: object) -> str | None:
    """Normalize a cell value to a stripped, non-empty string or None."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _aggregate_donor_notes(raw_rows: list[tuple]) -> str | None:
    """Build the Donator.notes text from the B/C/H/M/N/O columns of all of a donor's rows.

    Each field is labeled and distinct values across rows are joined with
    "; " — a value that repeats identically across rows appears only once.
    """
    labels_and_cols = [
        ("Status", COL_STATUS),
        ("Ansprechpartner", COL_CONTACT),
        ("Homepage", COL_HOMEPAGE),
        ("Logo", COL_LOGO),
        ("Gutschein gültig bis", COL_GUTSCHEIN_BIS),
        ("Neu 2026", COL_NEU),
    ]
    parts: list[str] = []
    for label, col in labels_and_cols:
        seen: list[str] = []
        for row in raw_rows:
            text = _cell_text(row[col]) if col < len(row) else None
            if text and text not in seen:
                seen.append(text)
        if seen:
            parts.append(f"{label}: {'; '.join(seen)}")
    return "; ".join(parts) if parts else None


def _build_item(rows: list[tuple]) -> DraftItem:
    """Build one (possibly merged) DraftItem from a list of raw rows sharing the same merge key."""
    first = rows[0]
    item_name = _cell_text(first[COL_ITEM_NAME]) or "Unbenannter Preis"

    total_quantity = 0
    quantity_missing = False
    value_missing = False
    extra_notes: list[str] = []
    unit_price = 0.0

    for row in rows:
        raw_quantity = row[COL_ANZAHL] if COL_ANZAHL < len(row) else None
        raw_value = row[COL_WERT] if COL_WERT < len(row) else None
        quantity_number = _to_number(raw_quantity)
        value_number = _to_number(raw_value)

        if quantity_number is None or quantity_number <= 0:
            quantity_missing = True
            total_quantity += 1
            if raw_quantity is not None:
                extra_notes.append(f"Anzahl unbekannt: '{raw_quantity}'")
        else:
            total_quantity += int(quantity_number)

        if value_number is None:
            value_missing = True
            extra_notes.append("Wert unbekannt")
        else:
            row_quantity = quantity_number if quantity_number and quantity_number > 0 else 1
            unit_price = value_number / row_quantity

        row_notes = _cell_text(row[COL_NOTIZEN]) if COL_NOTIZEN < len(row) else None
        if row_notes:
            extra_notes.append(row_notes)

    min_tag = _to_number(first[COL_MIN_TAG]) if COL_MIN_TAG < len(first) else None
    max_tag = _to_number(first[COL_MAX_TAG]) if COL_MAX_TAG < len(first) else None

    return DraftItem(
        name=item_name,
        quantity=total_quantity,
        unit_price=round(unit_price, 2),
        notes="; ".join(extra_notes),
        raffle_start_day=int(min_tag) if min_tag else DEFAULT_RAFFLE_START_DAY,
        raffle_end_day=int(max_tag) if max_tag else DEFAULT_RAFFLE_END_DAY,
        value_missing=value_missing,
        quantity_missing=quantity_missing,
        merged_row_count=len(rows),
    )


def _merge_key(row: tuple) -> tuple:
    """The (donor name, item name, unit price) merge key for one row."""
    item_name = _cell_text(row[COL_ITEM_NAME]) or "Unbenannter Preis"
    raw_quantity = _to_number(row[COL_ANZAHL])
    raw_value = _to_number(row[COL_WERT])
    row_quantity = raw_quantity if raw_quantity and raw_quantity > 0 else 1
    unit_price = round(raw_value / row_quantity, 2) if raw_value is not None else 0.0
    return (row[COL_FIRMA], item_name, unit_price)


def parse_donator_sheet(workbook: openpyxl.Workbook, sheet_name: str = "2026") -> ParsedImport:
    """Parse the donor/item rows out of ``sheet_name`` in ``workbook``.

    Args:
        workbook: An already-opened openpyxl Workbook (``data_only=True``
            recommended so formula cells resolve to values).
        sheet_name: The sheet to read. Only this one sheet is parsed.

    Returns:
        A ParsedImport with one DraftDonator per distinct "Firma" value,
        each holding its merged DraftItems.

    Raises:
        SheetNotFoundError: If ``sheet_name`` isn't in the workbook.
    """
    if sheet_name not in workbook.sheetnames:
        raise SheetNotFoundError(sheet_name)

    ws = workbook[sheet_name]
    all_rows = list(ws.iter_rows(min_row=2, values_only=True))
    data_rows = [row for row in all_rows if row and row[COL_FIRMA]]

    donor_order: list[str] = []
    rows_by_donor: dict[str, list[tuple]] = {}
    for row in data_rows:
        name = str(row[COL_FIRMA]).strip()
        if name not in rows_by_donor:
            rows_by_donor[name] = []
            donor_order.append(name)
        rows_by_donor[name].append(row)

    donors: list[DraftDonator] = []
    for name in donor_order:
        rows = rows_by_donor[name]
        first_email = next((_cell_text(r[COL_EMAIL]) for r in rows if _cell_text(r[COL_EMAIL])), None)

        merge_groups: dict[tuple, list[tuple]] = {}
        merge_order: list[tuple] = []
        for row in rows:
            key = _merge_key(row)
            if key not in merge_groups:
                merge_groups[key] = []
                merge_order.append(key)
            merge_groups[key].append(row)

        items = [_build_item(merge_groups[key]) for key in merge_order]

        donors.append(
            DraftDonator(
                name=name,
                email=first_email,
                notes=_aggregate_donor_notes(rows),
                items=items,
            )
        )

    return ParsedImport(donors=donors)
```

- [ ] **Step 5: Run the tests to verify they pass**

```bash
cd App/Backend
pytest app/features/tombola/donator_import/domain/xlsx_parser_test.py -v
```

Expected: all tests pass. If `test_row_with_only_firma_and_nothing_else_is_still_included` fails on the `quantity_missing` assertion, check that `_to_number(None)` returns `None` (it does — `None` isn't a `Number` instance) so the `quantity_number is None` branch is taken correctly.

- [ ] **Step 6: Commit**

```bash
git add App/Backend/app/features/tombola/donator_import
git commit -m "feat: add xlsx parser for donator import"
```

---

### Task 5: Backend — import service (preview/commit orchestration)

**Files:**

- Create: `App/Backend/app/features/tombola/donator_import/domain/import_service.py`
- Create: `App/Backend/app/features/tombola/donator_import/domain/import_service_test.py`

**Interfaces:**

- Consumes: `parse_donator_sheet`, `DraftDonator`, `DraftItem`, `SheetNotFoundError` from Task 4's `xlsx_parser.py`; `DonatorService.create_donator`/`DonatorService.get_all_donators` and `ItemService.create_item` (existing).
- Produces: `ImportService.preview(file_bytes: bytes) -> ParsedImport` (re-exports the parser's result — a thin wrapper so routes never import the parser module directly); `ImportService.commit(donors: list[DraftDonator], year: int) -> ImportResult`, where `ImportResult` is a dataclass with `donators_created: int` and `items_created: int`.
- Raises: `ValidationError(error_code="import.invalid_file")` if the bytes aren't a valid xlsx; `ValidationError(error_code="import.sheet_not_found")` translating `SheetNotFoundError`.

- [ ] **Step 1: Write the failing tests**

Create `App/Backend/app/features/tombola/donator_import/domain/import_service_test.py`:

```python
import io

import openpyxl
import pytest

from app.core.shared.exceptions import ValidationError
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.donator_import.domain.import_service import ImportService
from app.features.tombola.item.domain.item_model import Item

HEADER_ROW = [
    "Firma", "da?", "Ansprech\npartner", "E-Mail", "Anzahl", None, "Notizen",
    "Homepage", "Wert", "Info", "min. Tag", "max. Tag", "Logo",
    "Gutschein gültig bis", "Neu 2026",
]


def _workbook_bytes(rows: list[tuple]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "2026"
    ws.append(HEADER_ROW)
    for row in rows:
        ws.append(row)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def test_preview_returns_parsed_donors(app):
    with app.app_context():
        data = _workbook_bytes(
            [("Firma 1", None, None, "a@b.de", 2, "Buch", "Notiz", None, 20, None, None, None, None, None, None)]
        )
        result = ImportService.preview(data)
        assert len(result.donors) == 1
        assert result.donors[0].name == "Firma 1"


def test_preview_rejects_invalid_file(app):
    with app.app_context():
        with pytest.raises(ValidationError) as exc_info:
            ImportService.preview(b"not an xlsx file")
        assert exc_info.value.error_code == "import.invalid_file"


def test_preview_rejects_missing_sheet(app):
    with app.app_context():
        wb = openpyxl.Workbook()
        wb.active.title = "some-other-sheet"
        buffer = io.BytesIO()
        wb.save(buffer)
        with pytest.raises(ValidationError) as exc_info:
            ImportService.preview(buffer.getvalue())
        assert exc_info.value.error_code == "import.sheet_not_found"


def test_commit_creates_donator_and_item(app, org_session):
    with app.app_context():
        data = _workbook_bytes(
            [("Firma 1", "ja", "Elke", "a@b.de", 2, "Buch", "Notiz", None, 20, None, None, None, None, None, None)]
        )
        parsed = ImportService.preview(data)

        result = ImportService.commit(parsed.donors, year=2026)

        assert result.donators_created == 1
        assert result.items_created == 1
        donator = org_session.query(Donator).filter_by(name="Firma 1").one()
        assert donator.email == "a@b.de"
        assert "Elke" in (donator.notes or "")
        item = org_session.query(Item).filter_by(donator_id=donator.id).one()
        assert item.name == "Buch"
        assert item.quantity == 2
        assert float(item.unit_price) == 10.0
        assert item.year == 2026


def test_commit_with_empty_donor_list_creates_nothing(app, org_session):
    with app.app_context():
        result = ImportService.commit([], year=2026)
        assert result.donators_created == 0
        assert result.items_created == 0
```

Check `App/Backend/app/conftest.py` for the exact name of the fixture that yields the current org DB session inside an app context (used above as `org_session`) — grep for `get_current_org_session` usage inside existing service-level tests (e.g. `App/Backend/app/features/tombola/item/domain/item_service_test.py`) and use whatever fixture/pattern those tests already use instead if the name differs; do not invent a fixture that doesn't exist.

- [ ] **Step 2: Run the tests to verify they fail**

```bash
cd App/Backend
pytest app/features/tombola/donator_import/domain/import_service_test.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named '...import_service'`.

- [ ] **Step 3: Implement the service**

Create `App/Backend/app/features/tombola/donator_import/domain/import_service.py`:

```python
"""Orchestrates the donator-import parser into actual Donator/Item writes."""

import io
from dataclasses import dataclass

import openpyxl
from openpyxl.utils.exceptions import InvalidFileException

from app.core.shared.exceptions import ValidationError
from app.features.membership.donator.domain.services import DonatorService
from app.features.tombola.donator_import.domain.xlsx_parser import (
    DraftDonator,
    ParsedImport,
    SheetNotFoundError,
    parse_donator_sheet,
)
from app.features.tombola.item.domain.item_service import ItemService

SHEET_NAME = "2026"


@dataclass
class ImportResult:
    """Summary of a completed commit()."""

    donators_created: int
    items_created: int


class ImportService:
    """Service class for the donator/item Excel import feature."""

    @staticmethod
    def preview(file_bytes: bytes) -> ParsedImport:
        """Parse an uploaded workbook's bytes into draft donors/items, without writing anything.

        Raises:
            ValidationError: ``import.invalid_file`` if the bytes aren't a
                readable xlsx workbook; ``import.sheet_not_found`` if the
                fixed sheet name isn't present.
        """
        try:
            workbook = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
        except InvalidFileException as e:
            raise ValidationError("Uploaded file is not a valid xlsx workbook", error_code="import.invalid_file") from e  # noqa: TRY003

        try:
            return parse_donator_sheet(workbook, sheet_name=SHEET_NAME)
        except SheetNotFoundError as e:
            raise ValidationError(f"Sheet '{SHEET_NAME}' not found in workbook", error_code="import.sheet_not_found") from e  # noqa: TRY003

    @staticmethod
    def commit(donors: list[DraftDonator], year: int) -> ImportResult:
        """Write the given draft donors/items to the database.

        Each donor becomes one Donator row; each of its items becomes one
        Item row via the existing DonatorService/ItemService (so the same
        validation — e.g. year-locked-after-draw — applies as manual
        creation would get).
        """
        donators_created = 0
        items_created = 0

        for draft_donor in donors:
            donator = DonatorService.create_donator(
                name=draft_donor.name,
                email=draft_donor.email,
                notes=draft_donor.notes,
            )
            donators_created += 1

            for draft_item in draft_donor.items:
                ItemService.create_item(
                    name=draft_item.name,
                    quantity=draft_item.quantity,
                    donator_id=donator.id,
                    unit_price=draft_item.unit_price,
                    raffle_start_day=draft_item.raffle_start_day,
                    raffle_end_day=draft_item.raffle_end_day,
                    year=year,
                    notes=draft_item.notes or None,
                )
                items_created += 1

        return ImportResult(donators_created=donators_created, items_created=items_created)
```

- [ ] **Step 4: Run the tests to verify they pass**

```bash
cd App/Backend
pytest app/features/tombola/donator_import/domain/import_service_test.py -v
```

Expected: all pass. If the fixture name from Step 1 doesn't match what's actually available, fix the test (not the service) to use the correct existing fixture.

- [ ] **Step 5: Commit**

```bash
git add App/Backend/app/features/tombola/donator_import/domain/import_service.py App/Backend/app/features/tombola/donator_import/domain/import_service_test.py
git commit -m "feat: add donator import service (preview/commit)"
```

---

### Task 6: Backend — import API routes (`preview`, `commit`)

**Files:**

- Create: `App/Backend/app/features/tombola/donator_import/api/__init__.py` (empty)
- Create: `App/Backend/app/features/tombola/donator_import/api/api_models.py`
- Create: `App/Backend/app/features/tombola/donator_import/api/routes.py`
- Create: `App/Backend/app/features/tombola/donator_import/api/routes_test.py`
- Modify: `App/Backend/app/core/config/app_factory_helpers.py`
- Modify: `App/Frontend/src/shared/i18n/locales/shared.de.json`, `shared.en.json`

**Interfaces:**

- Consumes: `ImportService.preview`/`ImportService.commit`, `AppSetting.get_bool` (Task 3's key), `feature_permission_required("donors")` (existing).
- Produces: `POST /api/donators/import/preview` (multipart, field name `file`) → JSON list of draft donors/items; `POST /api/donators/import/commit` (JSON body `{"donors": [...], "year": int}`) → `{"donators_created": int, "items_created": int}`.

- [ ] **Step 1: Create the package init**

```bash
touch App/Backend/app/features/tombola/donator_import/api/__init__.py
```

- [ ] **Step 2: Define the response schema**

Create `App/Backend/app/features/tombola/donator_import/api/api_models.py`:

```python
"""API models for the donator-import preview/commit endpoints."""

from flask_restx import fields

from app import api

import_draft_item = api.model(
    "ImportDraftItem",
    {
        "name": fields.String(description="Item name"),
        "quantity": fields.Integer(description="Item quantity"),
        "unit_price": fields.Float(description="Computed per-unit price"),
        "notes": fields.String(description="Item notes, including any fallback annotations"),
        "raffle_start_day": fields.Integer(description="First raffle day (1-24)"),
        "raffle_end_day": fields.Integer(description="Last raffle day (1-24)"),
        "value_missing": fields.Boolean(description="True if the source row had no parseable value"),
        "quantity_missing": fields.Boolean(description="True if the source row had no parseable quantity"),
        "merged_row_count": fields.Integer(description="Number of source rows merged into this item"),
    },
)

import_draft_donator = api.model(
    "ImportDraftDonator",
    {
        "name": fields.String(description="Donator name"),
        "email": fields.String(description="Donator email", allow_null=True),
        "notes": fields.String(description="Aggregated donator notes", allow_null=True),
        "items": fields.List(fields.Nested(import_draft_item)),
    },
)

import_preview_response = api.model(
    "ImportPreviewResponse",
    {"donors": fields.List(fields.Nested(import_draft_donator))},
)

import_commit_response = api.model(
    "ImportCommitResponse",
    {
        "donators_created": fields.Integer(),
        "items_created": fields.Integer(),
    },
)
```

- [ ] **Step 3: Implement the routes**

Create `App/Backend/app/features/tombola/donator_import/api/routes.py`:

```python
"""Routes for the donator/item Excel import feature."""

from dataclasses import asdict

from flask import request
from flask_restx import Namespace, Resource

from app.core.shared.exceptions import PermissionError, ValidationError
from app.core.shared.utils.auth import feature_permission_required
from app.features.membership.organization.domain.app_setting_model import AppSetting
from app.features.tombola.donator_import.api.api_models import (
    import_commit_response,
    import_preview_response,
)
from app.features.tombola.donator_import.domain.import_service import ImportService
from app.features.tombola.donator_import.domain.xlsx_parser import DraftDonator, DraftItem

donator_import_ns = Namespace("donator-import", description="Donator/item Excel import")


def _require_feature_enabled() -> None:
    """Raise PermissionError with error_code=import.feature_disabled unless the flag is on.

    Re-checked independently in both preview and commit — the frontend
    hiding the import button is a convenience, not the enforcement point.
    """
    if not AppSetting.get_bool("xlsx_import_enabled", default=False):
        raise PermissionError("Excel import feature is disabled", error_code="import.feature_disabled")  # noqa: TRY003


def _drafts_from_payload(donors_payload: list[dict]) -> list[DraftDonator]:
    """Rebuild DraftDonator/DraftItem objects from the commit request's JSON body."""
    return [
        DraftDonator(
            name=d["name"],
            email=d.get("email"),
            notes=d.get("notes"),
            items=[
                DraftItem(
                    name=i["name"],
                    quantity=i["quantity"],
                    unit_price=i["unit_price"],
                    notes=i.get("notes", ""),
                    raffle_start_day=i.get("raffle_start_day", 1),
                    raffle_end_day=i.get("raffle_end_day", 24),
                    value_missing=i.get("value_missing", False),
                    quantity_missing=i.get("quantity_missing", False),
                    merged_row_count=i.get("merged_row_count", 1),
                )
                for i in d.get("items", [])
            ],
        )
        for d in donors_payload
    ]


@donator_import_ns.route("/preview", strict_slashes=False)
class DonatorImportPreview(Resource):
    """Parses an uploaded xlsx workbook without writing anything."""

    @donator_import_ns.doc("preview_donator_import", security="jwt")
    @donator_import_ns.marshal_with(import_preview_response)
    @feature_permission_required("donors")
    def post(self):
        """Parse the uploaded workbook and return draft donors/items."""
        _require_feature_enabled()

        if "file" not in request.files:
            raise ValidationError("No file uploaded", error_code="import.invalid_file")  # noqa: TRY003

        file_bytes = request.files["file"].read()
        parsed = ImportService.preview(file_bytes)
        return {"donors": [asdict(d) for d in parsed.donors]}


@donator_import_ns.route("/commit", strict_slashes=False)
class DonatorImportCommit(Resource):
    """Writes a (possibly admin-edited) set of draft donors/items to the database."""

    @donator_import_ns.doc("commit_donator_import", security="jwt")
    @donator_import_ns.marshal_with(import_commit_response)
    @feature_permission_required("donors")
    def post(self):
        """Commit the given draft donors/items for the given year."""
        _require_feature_enabled()

        data = request.json or {}
        donors_payload = data.get("donors")
        year = data.get("year")
        if not isinstance(donors_payload, list) or not donors_payload:
            raise ValidationError("'donors' must be a non-empty list", error_code="import.invalid_payload")  # noqa: TRY003
        if not isinstance(year, int):
            raise ValidationError("'year' must be an integer", error_code="import.invalid_payload")  # noqa: TRY003

        drafts = _drafts_from_payload(donors_payload)
        result = ImportService.commit(drafts, year=year)
        return {"donators_created": result.donators_created, "items_created": result.items_created}
```

- [ ] **Step 4: Register the namespace**

In `App/Backend/app/core/config/app_factory_helpers.py`, import `donator_import_ns` alongside the other namespace imports at the top of the file (find the existing `from app.features.membership.donator.api.routes import donator_ns` line and add a matching one below it: `from app.features.tombola.donator_import.api.routes import donator_import_ns`), then add:

```python
    api.add_namespace(donator_import_ns, path="/api/donators/import")
```

directly below the existing `api.add_namespace(donator_ns, path="/api/donators")` line.

- [ ] **Step 5: Write the route tests**

Create `App/Backend/app/features/tombola/donator_import/api/routes_test.py`:

```python
import io

import openpyxl
import pytest

from app import db
from app.features.membership.auth.domain.user_permission_model import UserPermission
from app.features.membership.organization.domain.app_setting_model import AppSetting

HEADER_ROW = [
    "Firma", "da?", "Ansprech\npartner", "E-Mail", "Anzahl", None, "Notizen",
    "Homepage", "Wert", "Info", "min. Tag", "max. Tag", "Logo",
    "Gutschein gültig bis", "Neu 2026",
]


@pytest.fixture(autouse=True)
def _grant_donors_permission(app, test_user):
    with app.app_context():
        db.session.add(UserPermission(user_id=test_user["id"], feature="donors"))
        db.session.commit()


def _enable_feature(app):
    with app.app_context():
        AppSetting.set_bool("xlsx_import_enabled", True)


def _workbook_file(rows: list[tuple]):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "2026"
    ws.append(HEADER_ROW)
    for row in rows:
        ws.append(row)
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def test_preview_returns_draft_donors(app, client, auth_headers):
    _enable_feature(app)
    file_buffer = _workbook_file(
        [("Firma 1", None, None, "a@b.de", 2, "Buch", "Notiz", None, 20, None, None, None, None, None, None)]
    )

    response = client.post(
        "/api/donators/import/preview",
        data={"file": (file_buffer, "import.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["donors"]) == 1
    assert data["donors"][0]["name"] == "Firma 1"


def test_preview_returns_403_when_feature_disabled(app, client, auth_headers):
    # Feature defaults to disabled — no _enable_feature call.
    file_buffer = _workbook_file([("Firma 1", None, None, None, 1, "x", "y", None, 10, None, None, None, None, None, None)])

    response = client.post(
        "/api/donators/import/preview",
        data={"file": (file_buffer, "import.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "import.feature_disabled"


def test_preview_returns_400_for_non_xlsx_file(app, client, auth_headers):
    _enable_feature(app)

    response = client.post(
        "/api/donators/import/preview",
        data={"file": (io.BytesIO(b"not an xlsx"), "import.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert response.get_json()["error_code"] == "import.invalid_file"


def test_commit_creates_donator_and_item(app, client, auth_headers):
    _enable_feature(app)
    payload = {
        "year": 2026,
        "donors": [
            {
                "name": "Firma 1",
                "email": "a@b.de",
                "notes": None,
                "items": [
                    {
                        "name": "Buch",
                        "quantity": 2,
                        "unit_price": 10.0,
                        "notes": "",
                        "raffle_start_day": 1,
                        "raffle_end_day": 24,
                        "value_missing": False,
                        "quantity_missing": False,
                        "merged_row_count": 1,
                    }
                ],
            }
        ],
    }

    response = client.post("/api/donators/import/commit", json=payload, headers=auth_headers)

    assert response.status_code == 200
    data = response.get_json()
    assert data["donators_created"] == 1
    assert data["items_created"] == 1


def test_commit_returns_403_when_feature_disabled(app, client, auth_headers):
    payload = {"year": 2026, "donors": [{"name": "Firma 1", "email": None, "notes": None, "items": []}]}

    response = client.post("/api/donators/import/commit", json=payload, headers=auth_headers)

    assert response.status_code == 403
    assert response.get_json()["error_code"] == "import.feature_disabled"
```

Check whether `client`/`auth_headers` here need `test_user` explicitly requested (some existing donator tests only request `app, client, auth_headers` and rely on `auth_headers` internally provisioning the user) — match whatever `App/Backend/app/features/membership/donator/api/routes_test.py` already does; adjust fixture args here to match exactly if they differ.

- [ ] **Step 6: Add the new error codes' translations**

In `App/Frontend/src/shared/i18n/locales/shared.de.json`, inside `errors`, add a new `import` object (alongside the existing `block`, `auth`, etc. objects):

```json
  "import": {
    "feature_disabled": "Der Excel-Import ist derzeit deaktiviert.",
    "invalid_file": "Die Datei konnte nicht gelesen werden. Bitte eine gültige .xlsx-Datei hochladen.",
    "sheet_not_found": "Das Tabellenblatt \"2026\" wurde in der Datei nicht gefunden.",
    "invalid_payload": "Die Import-Daten sind ungültig."
  },
```

In `shared.en.json`, add the matching English block:

```json
  "import": {
    "feature_disabled": "Excel import is currently disabled.",
    "invalid_file": "The file could not be read. Please upload a valid .xlsx file.",
    "sheet_not_found": "The \"2026\" sheet was not found in the file.",
    "invalid_payload": "The import data is invalid."
  },
```

- [ ] **Step 7: Run the tests**

```bash
cd App/Backend
pytest app/features/tombola/donator_import -v
```

Expected: all pass.

- [ ] **Step 8: Commit**

```bash
git add App/Backend/app/features/tombola/donator_import App/Backend/app/core/config/app_factory_helpers.py App/Frontend/src/shared/i18n/locales
git commit -m "feat: add donator import preview/commit API endpoints"
```

---

### Task 7: Frontend — SuperAdmin toggle for the import feature

**Files:**

- Create: `App/Frontend/src/screens/SuperAdminScreen/components/OrganizationList/useXlsxImportFeatureToggle.ts`
- Modify: `App/Frontend/src/shared/services/organization/appSettingService/appSettingService.ts`
- Modify: `App/Frontend/src/shared/constants/api.ts`
- Modify: `App/Frontend/src/screens/SuperAdminScreen/components/OrganizationList/OrganizationList.tsx`
- Modify: `App/Frontend/src/shared/i18n/locales/shared.de.json`, `shared.en.json`

**Interfaces:**

- Produces: `appSettingService.getXlsxImportEnabled(): Promise<boolean>`, `appSettingService.setXlsxImportEnabled(enabled: boolean): Promise<boolean>` — Task 9's `DonatorList` calls `getXlsxImportEnabled` to decide whether to show the import button.

- [ ] **Step 1: Add the API constant**

In `App/Frontend/src/shared/constants/api.ts`, directly below `export const APP_SETTINGS_DEMO_FEATURE = '/api/admin/settings/demo-feature' as const`, add:

```typescript
export const APP_SETTINGS_XLSX_IMPORT = '/api/admin/settings/xlsx-import' as const
```

- [ ] **Step 2: Extend `appSettingService`**

In `App/Frontend/src/shared/services/organization/appSettingService/appSettingService.ts`, add the import:

```typescript
import { APP_SETTINGS_DEMO_FEATURE, APP_SETTINGS_XLSX_IMPORT } from '@shared/constants/api'
```

Add a second response interface and two methods to the exported object, mirroring the demo-feature pair exactly:

```typescript
interface XlsxImportSettingResponse {
  xlsx_import_enabled: boolean
}
```

```typescript
  getXlsxImportEnabled: async (): Promise<boolean> => {
    const response = await apiService.get<XlsxImportSettingResponse>(APP_SETTINGS_XLSX_IMPORT)
    return (response as unknown as XlsxImportSettingResponse).xlsx_import_enabled
  },

  setXlsxImportEnabled: async (enabled: boolean): Promise<boolean> => {
    const response = await apiService.put<XlsxImportSettingResponse, { enabled: boolean }>(
      APP_SETTINGS_XLSX_IMPORT,
      { enabled }
    )
    return (response as unknown as XlsxImportSettingResponse).xlsx_import_enabled
  },
```

- [ ] **Step 3: Add the locale strings**

In `shared.de.json`, inside `organizations`, add a new `xlsx_import` object alongside the existing `demo_feature` one:

```json
    "xlsx_import": {
      "toggle_label": "Excel-Import zulassen",
      "enabled_success": "Excel-Import wurde aktiviert",
      "disabled_success": "Excel-Import wurde deaktiviert",
      "toggle_error": "Fehler beim Ändern der Excel-Import-Einstellung",
      "load_error": "Fehler beim Laden der Excel-Import-Einstellung"
    }
```

(Note the trailing comma on the preceding `demo_feature` object's closing brace if it doesn't already have one — valid JSON requires it since another key follows.)

In `shared.en.json`, add the matching English block in the same position:

```json
    "xlsx_import": {
      "toggle_label": "Allow Excel import",
      "enabled_success": "Excel import was enabled",
      "disabled_success": "Excel import was disabled",
      "toggle_error": "Error changing the Excel import setting",
      "load_error": "Error loading the Excel import setting"
    }
```

- [ ] **Step 4: Write the hook**

Create `App/Frontend/src/screens/SuperAdminScreen/components/OrganizationList/useXlsxImportFeatureToggle.ts` — copy `useDemoFeatureToggle.ts` verbatim and rename: `useDemoFeatureToggle` → `useXlsxImportFeatureToggle`, `UseDemoFeatureToggleProps` → `UseXlsxImportFeatureToggleProps`, `UseDemoFeatureToggleResult` → `UseXlsxImportFeatureToggleResult`, `appSettingService.getDemoFeatureEnabled` → `appSettingService.getXlsxImportEnabled`, `appSettingService.setDemoFeatureEnabled` → `appSettingService.setXlsxImportEnabled`, and every `organizations.demo_feature.*` translation key → the matching `organizations.xlsx_import.*` key from Step 3. The default `enabled` state stays `false` (matches the backend's `default=False`, unlike the demo toggle's `default=true`).

- [ ] **Step 5: Wire the second `Switch` into `OrganizationList`**

In `App/Frontend/src/screens/SuperAdminScreen/components/OrganizationList/OrganizationList.tsx`, add the import:

```typescript
import { useXlsxImportFeatureToggle } from './useXlsxImportFeatureToggle'
```

Add the hook call next to the existing one:

```typescript
  const xlsxImportToggle = useXlsxImportFeatureToggle({ t, message })
```

Add a second label+`Switch` pair inside the existing `<Space>` block, after the demo-feature one:

```tsx
        <Text>{t('organizations.xlsx_import.toggle_label')}</Text>
        <Switch
          checked={xlsxImportToggle.enabled}
          loading={xlsxImportToggle.loading}
          onChange={xlsxImportToggle.toggle}
          aria-label={t('organizations.xlsx_import.toggle_label')}
        />
```

- [ ] **Step 6: Manually verify**

```bash
cd App/Frontend
npm run dev
```

Log in as a SuperAdmin, open the org list screen, confirm a second "Excel-Import zulassen" switch renders next to the demo toggle, defaults to off, and persists across a page reload after being toggled on.

- [ ] **Step 7: Run the frontend test suite for this screen**

```bash
cd App/Frontend
npx vitest run src/screens/SuperAdminScreen
```

Expected: existing tests still pass (no new test file needed here — this hook is a rename-copy of an already-tested pattern; if `OrganizationList.test.tsx` asserts on the exact set of rendered `Switch` elements, update that assertion to expect two).

- [ ] **Step 8: Commit**

```bash
git add App/Frontend/src/screens/SuperAdminScreen App/Frontend/src/shared/services/organization/appSettingService App/Frontend/src/shared/constants/api.ts App/Frontend/src/shared/i18n/locales
git commit -m "feat: add super-admin toggle for xlsx import feature"
```

---

### Task 8: Frontend — donator import service and types

**Files:**

- Create: `App/Frontend/src/shared/types/donatorImport.ts`
- Create: `App/Frontend/src/shared/services/donatorImport/donatorImportService/donatorImportService.ts`
- Create: `App/Frontend/src/shared/services/donatorImport/donatorImportService/index.ts`
- Create: `App/Frontend/src/shared/services/donatorImport/index.ts`
- Modify: `App/Frontend/src/shared/constants/api.ts`

**Interfaces:**

- Produces: `donatorImportService.preview(file: File): Promise<DraftDonator[]>`, `donatorImportService.commit(donors: DraftDonator[], year: number): Promise<ImportCommitResult>` — Task 9's `ImportDonatorsModal` calls both directly.

- [ ] **Step 1: Add the API constants**

In `App/Frontend/src/shared/constants/api.ts`, add:

```typescript
export const DONATOR_IMPORT_PREVIEW = '/api/donators/import/preview' as const
export const DONATOR_IMPORT_COMMIT = '/api/donators/import/commit' as const
```

- [ ] **Step 2: Define the types**

Create `App/Frontend/src/shared/types/donatorImport.ts`:

```typescript
/**
 * Types for the Excel donator/item import feature.
 */

/** One draft item (prize) parsed from the uploaded workbook. */
export interface DraftItem {
  name: string
  quantity: number
  unit_price: number
  notes: string
  raffle_start_day: number
  raffle_end_day: number
  value_missing: boolean
  quantity_missing: boolean
  merged_row_count: number
}

/** One draft donor, with its aggregated notes and its items. */
export interface DraftDonator {
  name: string
  email: string | null
  notes: string | null
  items: DraftItem[]
}

/** Response body of `POST /api/donators/import/preview`. */
export interface ImportPreviewResponse {
  donors: DraftDonator[]
}

/** Response body of `POST /api/donators/import/commit`. */
export interface ImportCommitResult {
  donators_created: number
  items_created: number
}
```

- [ ] **Step 3: Implement the service**

Create `App/Frontend/src/shared/services/donatorImport/donatorImportService/donatorImportService.ts`:

```typescript
/**
 * Donator Import API Service module
 *
 * Handles the Excel donator/item import feature's preview and commit calls.
 */

import apiService from '@shared/services/api/apiService'
import type { DraftDonator, ImportCommitResult, ImportPreviewResponse } from '@shared/types/donatorImport'
import { DONATOR_IMPORT_COMMIT, DONATOR_IMPORT_PREVIEW } from '@shared/constants/api'

const castResponse = <T>(response: unknown): T => {
  return response as T
}

export const donatorImportService = {
  /**
   * Upload an xlsx workbook and get back the parsed draft donors/items, without writing anything.
   * @param {File} file - The uploaded .xlsx file.
   * @returns {Promise<DraftDonator[]>} The parsed draft donors, each with its draft items.
   * @throws {ApiError} If the file is unreadable, the "2026" sheet is missing, or the feature is disabled.
   */
  preview: async (file: File): Promise<DraftDonator[]> => {
    const formData = new FormData()
    formData.append('file', file)
    const response = await apiService.post<ImportPreviewResponse, FormData>(
      DONATOR_IMPORT_PREVIEW,
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    )
    return castResponse<ImportPreviewResponse>(response).donors
  },

  /**
   * Commit a (possibly admin-edited) set of draft donors/items for the given year.
   * @param {DraftDonator[]} donors - The draft donors to persist, from a prior `preview()` call.
   * @param {number} year - The target raffle year for the created items.
   * @returns {Promise<ImportCommitResult>} How many donators/items were created.
   * @throws {ApiError} If the payload is invalid or the feature is disabled.
   */
  commit: async (donors: DraftDonator[], year: number): Promise<ImportCommitResult> => {
    const response = await apiService.post<ImportCommitResult, { donors: DraftDonator[]; year: number }>(
      DONATOR_IMPORT_COMMIT,
      { donors, year }
    )
    return castResponse<ImportCommitResult>(response)
  },
}

export default donatorImportService
```

- [ ] **Step 4: Add the barrel files**

Create `App/Frontend/src/shared/services/donatorImport/donatorImportService/index.ts`:

```typescript
export { donatorImportService, default } from './donatorImportService'
```

Create `App/Frontend/src/shared/services/donatorImport/index.ts`:

```typescript
export { donatorImportService, default } from './donatorImportService'
```

- [ ] **Step 5: Typecheck**

```bash
cd App/Frontend
npx tsc --noEmit
```

Expected: no new errors.

- [ ] **Step 6: Commit**

```bash
git add App/Frontend/src/shared/types/donatorImport.ts App/Frontend/src/shared/services/donatorImport App/Frontend/src/shared/constants/api.ts
git commit -m "feat: add donator import frontend service and types"
```

---

### Task 9: Frontend — `ImportDonatorsModal` component

**Files:**

- Create: `App/Frontend/src/screens/DonatorManagementScreen/components/ImportDonatorsModal/ImportDonatorsModal.tsx`
- Create: `App/Frontend/src/screens/DonatorManagementScreen/components/ImportDonatorsModal/index.ts`
- Create: `App/Frontend/src/screens/DonatorManagementScreen/components/ImportDonatorsModal/ImportDonatorsModal.test.tsx`
- Modify: `App/Frontend/src/shared/i18n/locales/shared.de.json`, `shared.en.json`

**Interfaces:**

- Consumes: `donatorImportService.preview`/`commit` (Task 8), `DraftDonator`/`DraftItem` types (Task 8).
- Produces: `<ImportDonatorsModal open: boolean onCancel: () => void onImported: () => void />` — Task 10's `DonatorList` renders this directly and uses `onImported` to trigger its own reload.

- [ ] **Step 1: Add the locale strings**

In `shared.de.json`, inside `donators`, add a new `import` object (alongside `form`):

```json
  "import": {
    "button_label": "Aus Excel importieren",
    "modal_title": "Spender aus Excel importieren",
    "upload_label": "Excel-Datei (.xlsx)",
    "upload_hint": "Datei hierher ziehen oder klicken zum Auswählen",
    "year_label": "Ziel-Jahr",
    "preview_button": "Vorschau anzeigen",
    "commit_button": "Importieren",
    "cancel_button": "Abbrechen",
    "preview_error": "Die Datei konnte nicht verarbeitet werden.",
    "commit_error": "Der Import ist fehlgeschlagen.",
    "commit_success": "{{donators}} Spender und {{items}} Preise wurden importiert.",
    "no_file_error": "Bitte zuerst eine Datei auswählen.",
    "value_missing_badge": "Wert fehlt",
    "quantity_missing_badge": "Anzahl fehlt",
    "merged_badge": "{{count}} Zeilen zusammengeführt",
    "column_donator": "Spender",
    "column_item": "Preis",
    "column_quantity": "Anzahl",
    "column_unit_price": "Einzelpreis",
    "selected_count": "{{selected}} von {{total}} Zeilen ausgewählt"
  },
```

In `shared.en.json`, add the matching English block:

```json
  "import": {
    "button_label": "Import from Excel",
    "modal_title": "Import donators from Excel",
    "upload_label": "Excel file (.xlsx)",
    "upload_hint": "Drag a file here or click to select",
    "year_label": "Target year",
    "preview_button": "Show preview",
    "commit_button": "Import",
    "cancel_button": "Cancel",
    "preview_error": "The file could not be processed.",
    "commit_error": "The import failed.",
    "commit_success": "Imported {{donators}} donators and {{items}} items.",
    "no_file_error": "Please select a file first.",
    "value_missing_badge": "Value missing",
    "quantity_missing_badge": "Quantity missing",
    "merged_badge": "{{count}} rows merged",
    "column_donator": "Donator",
    "column_item": "Item",
    "column_quantity": "Quantity",
    "column_unit_price": "Unit price",
    "selected_count": "{{selected}} of {{total}} rows selected"
  },
```

- [ ] **Step 2: Write the failing test**

Create `App/Frontend/src/screens/DonatorManagementScreen/components/ImportDonatorsModal/ImportDonatorsModal.test.tsx`:

```tsx
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { server } from '@shared/test/mswServer'
import { TestWrapper } from '@shared/test/TestWrapper'
import { ImportDonatorsModal } from './ImportDonatorsModal'

describe('ImportDonatorsModal', () => {
  const onCancel = vi.fn()
  const onImported = vi.fn()

  beforeEach(() => {
    onCancel.mockClear()
    onImported.mockClear()
  })

  it('previews a file and shows draft rows with badges', async () => {
    server.use(
      http.post('*/api/donators/import/preview', () =>
        HttpResponse.json({
          success: true,
          data: {
            donors: [
              {
                name: 'Firma 1',
                email: 'a@b.de',
                notes: null,
                items: [
                  {
                    name: 'Buch',
                    quantity: 1,
                    unit_price: 0,
                    notes: 'Wert unbekannt',
                    raffle_start_day: 1,
                    raffle_end_day: 24,
                    value_missing: true,
                    quantity_missing: false,
                    merged_row_count: 1,
                  },
                ],
              },
            ],
          },
        })
      )
    )

    render(
      <TestWrapper>
        <ImportDonatorsModal open onCancel={onCancel} onImported={onImported} />
      </TestWrapper>
    )

    const file = new File(['dummy'], 'import.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    })
    const input = screen.getByTestId('import-file-input')
    await userEvent.upload(input, file)

    fireEvent.click(screen.getByText('Vorschau anzeigen'))

    await waitFor(() => {
      expect(screen.getByText('Firma 1')).toBeInTheDocument()
      expect(screen.getByText('Buch')).toBeInTheDocument()
      expect(screen.getByText('Wert fehlt')).toBeInTheDocument()
    })
  })

  it('commits the selected rows and calls onImported', async () => {
    server.use(
      http.post('*/api/donators/import/preview', () =>
        HttpResponse.json({
          success: true,
          data: {
            donors: [
              {
                name: 'Firma 1',
                email: null,
                notes: null,
                items: [
                  {
                    name: 'Buch',
                    quantity: 1,
                    unit_price: 5,
                    notes: '',
                    raffle_start_day: 1,
                    raffle_end_day: 24,
                    value_missing: false,
                    quantity_missing: false,
                    merged_row_count: 1,
                  },
                ],
              },
            ],
          },
        })
      ),
      http.post('*/api/donators/import/commit', () =>
        HttpResponse.json({
          success: true,
          data: { donators_created: 1, items_created: 1 },
        })
      )
    )

    render(
      <TestWrapper>
        <ImportDonatorsModal open onCancel={onCancel} onImported={onImported} />
      </TestWrapper>
    )

    const file = new File(['dummy'], 'import.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    })
    await userEvent.upload(screen.getByTestId('import-file-input'), file)
    fireEvent.click(screen.getByText('Vorschau anzeigen'))
    await waitFor(() => expect(screen.getByText('Firma 1')).toBeInTheDocument())

    fireEvent.click(screen.getByText('Importieren'))

    await waitFor(() => expect(onImported).toHaveBeenCalled())
  })
})
```

Check `App/Frontend/src/shared/test/` (or wherever this repo's existing screen tests import `TestWrapper`/MSW `server` from — grep an existing test like `DonatorList.test.tsx` if one exists, or another `EntityList`-based screen test) for the actual import paths and adjust the two imports above to match; don't invent paths.

- [ ] **Step 3: Run the test to verify it fails**

```bash
cd App/Frontend
npx vitest run src/screens/DonatorManagementScreen/components/ImportDonatorsModal
```

Expected: FAIL — module not found.

- [ ] **Step 4: Implement the component**

Create `App/Frontend/src/screens/DonatorManagementScreen/components/ImportDonatorsModal/ImportDonatorsModal.tsx`:

```tsx
/**
 * ImportDonatorsModal Component
 * Upload an xlsx workbook, preview the parsed donators/items, then commit the selection.
 */

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Modal, Upload, InputNumber, Button, Table, Tag, Space, Typography, App } from 'antd'
import { InboxOutlined } from '@ant-design/icons'
import type { UploadFile, UploadProps } from 'antd'
import type { ColumnsType } from 'antd/lib/table'
import donatorImportService from '@shared/services/donatorImport/donatorImportService'
import type { DraftDonator, DraftItem } from '@shared/types/donatorImport'
import { translateApiError } from '@shared/utils'

const { Dragger } = Upload
const { Text } = Typography

/** One flattened preview row: one item, with its parent donator's name attached. */
interface PreviewRow {
  key: string
  donatorIndex: number
  itemIndex: number
  donatorName: string
  item: DraftItem
}

interface ImportDonatorsModalProps {
  open: boolean
  onCancel: () => void
  onImported: () => void
}

/**
 * ImportDonatorsModal - Upload/preview/commit flow for the Excel donator import.
 * @param props - Component props.
 * @param props.open - Whether the modal is visible.
 * @param props.onCancel - Called when the user cancels or closes the modal.
 * @param props.onImported - Called after a successful commit, so the caller can reload its list.
 * @returns The import modal.
 */
export function ImportDonatorsModal({ open, onCancel, onImported }: ImportDonatorsModalProps) {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()

  const [file, setFile] = useState<File | null>(null)
  const [year, setYear] = useState<number>(new Date().getFullYear())
  const [draftDonors, setDraftDonors] = useState<DraftDonator[] | null>(null)
  const [selectedKeys, setSelectedKeys] = useState<string[]>([])
  const [previewLoading, setPreviewLoading] = useState(false)
  const [commitLoading, setCommitLoading] = useState(false)

  const reset = () => {
    setFile(null)
    setDraftDonors(null)
    setSelectedKeys([])
  }

  const handleCancel = () => {
    reset()
    onCancel()
  }

  const uploadProps: UploadProps = {
    accept: '.xlsx',
    maxCount: 1,
    beforeUpload: (uploadFile: UploadFile) => {
      setFile(uploadFile as unknown as File)
      return false
    },
    onRemove: () => setFile(null),
  }

  const handlePreview = async () => {
    if (!file) {
      message.error(t('donators.import.no_file_error'))
      return
    }
    setPreviewLoading(true)
    try {
      const donors = await donatorImportService.preview(file)
      setDraftDonors(donors)
      const rows = flattenRows(donors)
      setSelectedKeys(rows.map((r) => r.key))
    } catch (error: unknown) {
      message.error(translateApiError(error, t('donators.import.preview_error')))
    } finally {
      setPreviewLoading(false)
    }
  }

  const handleCommit = async () => {
    if (!draftDonors) return
    setCommitLoading(true)
    try {
      const selectedDonors = buildSelectedDonors(draftDonors, selectedKeys)
      const result = await donatorImportService.commit(selectedDonors, year)
      message.success(
        t('donators.import.commit_success', {
          donators: result.donators_created,
          items: result.items_created,
        })
      )
      reset()
      onImported()
    } catch (error: unknown) {
      message.error(translateApiError(error, t('donators.import.commit_error')))
    } finally {
      setCommitLoading(false)
    }
  }

  const rows: PreviewRow[] = draftDonors ? flattenRows(draftDonors) : []

  const columns: ColumnsType<PreviewRow> = [
    { title: t('donators.import.column_donator'), dataIndex: 'donatorName', key: 'donator' },
    {
      title: t('donators.import.column_item'),
      key: 'item',
      render: (_, row) => (
        <Space direction="vertical" size={0}>
          <Text>{row.item.name}</Text>
          {row.item.value_missing && <Tag color="orange">{t('donators.import.value_missing_badge')}</Tag>}
          {row.item.quantity_missing && (
            <Tag color="orange">{t('donators.import.quantity_missing_badge')}</Tag>
          )}
          {row.item.merged_row_count > 1 && (
            <Tag color="blue">
              {t('donators.import.merged_badge', { count: row.item.merged_row_count })}
            </Tag>
          )}
        </Space>
      ),
    },
    { title: t('donators.import.column_quantity'), key: 'quantity', render: (_, row) => row.item.quantity },
    {
      title: t('donators.import.column_unit_price'),
      key: 'unit_price',
      render: (_, row) => row.item.unit_price.toFixed(2),
    },
  ]

  return (
    <Modal
      title={t('donators.import.modal_title')}
      open={open}
      onCancel={handleCancel}
      width={800}
      footer={null}
      destroyOnClose
    >
      {!draftDonors && (
        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          <Dragger {...uploadProps} data-testid="import-file-input">
            <p className="ant-upload-drag-icon">
              <InboxOutlined />
            </p>
            <p className="ant-upload-text">{t('donators.import.upload_hint')}</p>
          </Dragger>
          <Space>
            <Text>{t('donators.import.year_label')}</Text>
            <InputNumber value={year} onChange={(v) => setYear(v ?? new Date().getFullYear())} />
          </Space>
          <Space>
            <Button onClick={handleCancel}>{t('donators.import.cancel_button')}</Button>
            <Button type="primary" loading={previewLoading} onClick={handlePreview}>
              {t('donators.import.preview_button')}
            </Button>
          </Space>
        </Space>
      )}

      {draftDonors && (
        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          <Text>
            {t('donators.import.selected_count', { selected: selectedKeys.length, total: rows.length })}
          </Text>
          <Table<PreviewRow>
            rowKey="key"
            columns={columns}
            dataSource={rows}
            pagination={false}
            rowSelection={{
              selectedRowKeys: selectedKeys,
              onChange: (keys) => setSelectedKeys(keys as string[]),
            }}
            scroll={{ y: 400 }}
          />
          <Space>
            <Button onClick={handleCancel}>{t('donators.import.cancel_button')}</Button>
            <Button
              type="primary"
              loading={commitLoading}
              disabled={selectedKeys.length === 0}
              onClick={handleCommit}
            >
              {t('donators.import.commit_button')}
            </Button>
          </Space>
        </Space>
      )}
    </Modal>
  )
}

/** Flattens draft donors' items into one row per item, keyed for Table/rowSelection. */
function flattenRows(donors: DraftDonator[]): PreviewRow[] {
  const rows: PreviewRow[] = []
  donors.forEach((donator, donatorIndex) => {
    donator.items.forEach((item, itemIndex) => {
      rows.push({
        key: `${donatorIndex}-${itemIndex}`,
        donatorIndex,
        itemIndex,
        donatorName: donator.name,
        item,
      })
    })
  })
  return rows
}

/** Rebuilds a DraftDonator[] containing only the items whose row key is in selectedKeys, dropping donators left with none. */
function buildSelectedDonors(donors: DraftDonator[], selectedKeys: string[]): DraftDonator[] {
  const selected = new Set(selectedKeys)
  return donors
    .map((donator, donatorIndex) => ({
      ...donator,
      items: donator.items.filter((_, itemIndex) => selected.has(`${donatorIndex}-${itemIndex}`)),
    }))
    .filter((donator) => donator.items.length > 0)
}
```

- [ ] **Step 5: Add the barrel file**

Create `App/Frontend/src/screens/DonatorManagementScreen/components/ImportDonatorsModal/index.ts`:

```typescript
export { ImportDonatorsModal } from './ImportDonatorsModal'
```

- [ ] **Step 6: Run the test to verify it passes**

```bash
cd App/Frontend
npx vitest run src/screens/DonatorManagementScreen/components/ImportDonatorsModal
```

Expected: both tests pass. If the MSW response envelope shape (`{success, data}`) doesn't match what `apiService`/`ApiResponse<T>` actually expects, check an existing MSW-based test in the repo (e.g. for `DonatorForm` or another `EntityList` screen) and match its exact response shape instead.

- [ ] **Step 7: Commit**

```bash
git add App/Frontend/src/screens/DonatorManagementScreen/components/ImportDonatorsModal App/Frontend/src/shared/i18n/locales
git commit -m "feat: add ImportDonatorsModal component"
```

---

### Task 10: Frontend — wire the import button into `DonatorList`

**Files:**

- Modify: `App/Frontend/src/screens/DonatorManagementScreen/components/DonatorList/DonatorList.tsx`

**Interfaces:**

- Consumes: `ImportDonatorsModal` (Task 9), `appSettingService.getXlsxImportEnabled` (Task 7).

- [ ] **Step 1: Add state and the flag check**

In `App/Frontend/src/screens/DonatorManagementScreen/components/DonatorList/DonatorList.tsx`, add the imports:

```typescript
import { useEffect, useState } from 'react'
import { Button, Space } from 'antd'
import { UploadOutlined } from '@ant-design/icons'
import appSettingService from '@shared/services/organization/appSettingService'
import { ImportDonatorsModal } from '../ImportDonatorsModal'
```

(merge `Space` into the existing `antd` import if `Space` isn't already imported there — it already is, per the current file; only add `Button` if missing.)

Inside `DonatorList`, before the `columns` definition, add:

```typescript
  const [importEnabled, setImportEnabled] = useState(false)
  const [importModalOpen, setImportModalOpen] = useState(false)
  const [listKey, setListKey] = useState(0)

  useEffect(() => {
    let cancelled = false
    appSettingService
      .getXlsxImportEnabled()
      .then((enabled) => {
        if (!cancelled) setImportEnabled(enabled)
      })
      .catch(() => {
        // Fails closed — if the flag can't be loaded, the button stays hidden.
      })
    return () => {
      cancelled = true
    }
  }, [])
```

- [ ] **Step 2: Render the button and modal**

Change the component's `return` from:

```tsx
  return (
    <EntityList<Donator>
```

to:

```tsx
  return (
    <>
      {importEnabled && (
        <Space style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 16 }}>
          <Button icon={<UploadOutlined />} onClick={() => setImportModalOpen(true)}>
            {t('donators.import.button_label')}
          </Button>
        </Space>
      )}
      <ImportDonatorsModal
        open={importModalOpen}
        onCancel={() => setImportModalOpen(false)}
        onImported={() => {
          setImportModalOpen(false)
          setListKey((k) => k + 1)
        }}
      />
      <EntityList<Donator>
        key={listKey}
```

and close the added fragment at the end — change the final:

```tsx
    />
  )
}
```

to:

```tsx
      />
    </>
  )
}
```

(indent the existing `<EntityList>` props block one level deeper to match, since it's now nested inside the fragment).

- [ ] **Step 3: Manually verify end-to-end**

With the backend running and `xlsx_import_enabled` turned on (Task 7's toggle):

```bash
make dev-backend
make dev-frontend
```

Log in as an org-admin, open the Donator screen, confirm the "Aus Excel importieren" button appears, upload a small test `.xlsx` (build one by hand in a spreadsheet app with the same header row as the fixtures above), preview it, deselect one row, commit, and confirm the Donator list refreshes with the new donator(s) and that a deselected row's item was not created.

- [ ] **Step 4: Run the frontend test suite for this screen**

```bash
cd App/Frontend
npx vitest run src/screens/DonatorManagementScreen
```

Expected: all pass, including Task 9's `ImportDonatorsModal` tests.

- [ ] **Step 5: Commit**

```bash
git add App/Frontend/src/screens/DonatorManagementScreen/components/DonatorList
git commit -m "feat: wire Excel import button into donator list"
```

---

## Self-Review Notes

- **Spec coverage:** Sheet-only-"2026" scoping (Task 4), missing-value fallback (Task 4), merge rule (Task 4), donor-notes aggregation (Task 4), `Donator.notes` schema change (Task 1/2), global SuperAdmin flag reusing `AppSetting` (Task 3/7), server-side flag re-check on both endpoints (Task 6), preview-before-commit UI (Task 9/10), row deselection instead of hard filtering (Task 4/9), error codes + translations (Task 6, 3) — all covered.
- **Placeholder scan:** No TBD/TODO; every step has literal code or an exact shell command.
- **Type consistency:** `DraftDonator`/`DraftItem` (Python, Task 4) and `DraftDonator`/`DraftItem` (TypeScript, Task 8) intentionally mirror each other field-for-field — verified against the `import_draft_donator`/`import_draft_item` Flask-RESTX models in Task 6 and the JSON shapes used in Task 9's MSW mocks.
- **Known follow-ups for the implementer:** Task 5/Task 6's test fixtures reference `org_session`/`test_user`/`auth_headers` fixture names inferred from existing donator tests — if `App/Backend/app/conftest.py` names them differently, fix the test code (not the production code) to match. Task 9's MSW response envelope is a best guess at `ApiResponse<T>`'s wire shape — verify against an existing passing MSW test before assuming a mismatch is a real bug.
