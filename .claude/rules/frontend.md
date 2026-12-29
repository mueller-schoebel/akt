---
paths:
  - "App/Frontend/**"
  - "App/CustomerPWA/**"
---

# Frontend rules

## 2. UI Consistency & Core Components

- **CRUD Lists & Tables**: For any CRUD listings, search, and pagination screens, **always** reuse the `<EntityList />` component (located in `@components/EntityList/EntityList`). Do not manually rebuild table logic, pagination, search inputs, or card titles.
  - **Documented exception**: `BlockAssignmentTable` (`@screens/ItemManagementScreen/components/ItemForm/BlockAssignmentTable`) intentionally builds its own `<Table>` instead of `<EntityList />` — it's a client-only, form-bound row editor (add/remove/edit assignment rows in local state) with no server fetch, no pagination, and no delete/create API calls, so it isn't a CRUD list. Before adding a new exception here, prefer migrating to `<EntityList />` first — only fall back to this pattern when the component genuinely isn't a paginated CRUD list. `BlockList` (`@screens/ItemManagementScreen/components/BlockList`) **used to be** a second documented exception (unpaginated `/blocks`, on the premise that block count stays small in practice) but was migrated onto `<EntityList />` in AT-176, which added `page`/`per_page`/`search`/`sort` params to `GET /api/blocks` — its lazy-loaded, expandable per-block item sub-table works fine via EntityList's `expandable` prop.
- **Action Buttons**: Custom actions on table rows must be defined using the `additionalActions` prop of `<EntityList />`. Use standard icon-only text buttons (e.g., `EditOutlined`, `DeleteOutlined`, `KeyOutlined` as `<Button type="text" />`) to match the rest of the application's clean design system.
- **Layout Constraints**: The layout wrapper adapts dynamically. Do not introduce hardcoded `maxWidth` constraints inside specific screen containers unless explicitly required.

## 3. Localization (i18n)

- **Locale Files**: When introducing new features, all user-facing strings must be defined in both `shared.de.json` and `shared.en.json` (inside `@shared/i18n/locales/`).
- **Test Assertions**: In integration and screen tests, assert against the translated text strings rather than placeholder translation keys, as the real i18n instance is fully initialized.

## 4. Testing Best Practices

- **Wrapper App Context**: When rendering screen components that call `App.useApp()` (e.g. via `EntityList` or hooks), wrap the test render tree in `<App>` from `antd` inside the `TestWrapper`.
- **Spinner Synchronization**:
  - Always wait for the loading spinner (`.ant-spin-spinning`) to disappear before performing user interactions inside tests.
  - For mutations that trigger a table refresh (e.g. create, edit, delete), wait for the reload transition (`.ant-spin-spinning` appearing and then disappearing) before ending the test. This prevents pending asynchronous network requests from outliving MSW handler cleanup.
- **MSW Interception**: Bypass JSDOM `pointer-events: none` limitations on loading states by using `fireEvent.click` for table row action buttons.
