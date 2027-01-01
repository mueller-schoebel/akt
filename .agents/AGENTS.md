# Agent Guidelines for AdventskalenderTombola

These guidelines ensure architectural consistency, clean localization (i18n), robust test execution, and proper UI consistency for all future agents.

## 1. Project Context & Architecture

- **Project Purpose**: AdventskalenderTombola is a management software for Advent calendar tombola events, orchestrating prize management (prizes, donors), customer management (winning numbers), year-based multi-tenancy, and tax-compliant documentation.
- **Tech Stack**: Full-stack web app with a React/TypeScript frontend (Vite) and Python/Flask backend.
- **Architecture**: Three-layered architecture with clear UI, API, and domain/data access separation. Proactive focus is on domain-correct draw behavior, traceable processes, and a maintainable codebase.
- **Customer PWA boundary**: `App/CustomerPWA/` and `App/Backend/app/features/customer_portal/` are owned by a university Projektpraktikum team building a separate customer-facing app (winning-number lookup, later self-service) — see `Docs/documentation/strategy/pp-team-integration.md` for the full design before changing either path. They follow the same rules as mainline (this file, DoDs, i18n, `error_code` conventions) but use commit scope `pwa`.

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

- **Agent runs**: prefer `make agent-run TARGET=<lint|type-check|docs|test-backend|...>` over raw `make lint`/test runs — same gates and exit code, condensed output, full log in `.agent-logs/` (see `Docs/documentation/strategy/process/ai-optimization/agent-run.md`). In a worktree run `make agent-setup` once (links `node_modules` and the backend venv of the main checkout and installs the git hooks, remove the links with `ARGS=--remove`); `agent-run` already puts Node 22 and the venv on `PATH`, so never prefix commands with `PATH=...` (it defeats the permission allow rules).

## 5. Error Handling

Backend domain errors are translated to user-facing text by **error code**, never by showing the raw backend message. This applies to every new endpoint and every new frontend error handler.

- **Backend — raise with an `error_code`**: All domain exceptions (`ValidationError`, `NotFoundError`, `AlreadyExistsError`, `AuthenticationError`, `PermissionError`, `DatabaseError`, `InvalidTypeError` in `app/core/shared/exceptions.py`) accept an `error_code` kwarg — a stable, dot-namespaced, machine-readable identifier such as `"user.username_exists"` or `"block.day_range_invalid"`. Always pass one when raising:
  ```python
  raise AlreadyExistsError("Username already exists", error_code="user.username_exists")
  ```
  Without an explicit `error_code`, the exception falls back to a generic per-type default (`validation_error`, `not_found`, …) — acceptable only for truly generic cases, not for anything a user should see a specific message for. The `message` string stays in English for logs/API consumers; it is **not** shown to end users. Keep the message static: never interpolate request values (usernames, emails, IDs, names, years, filter values) or `str(e)` of a database error, because the message ends up in logs and in the response body and the `error_code` already identifies the case. Constants such as limits or the list of allowed values are fine. `register_api_error_handlers` (`app/core/shared/utils/errors.py`) automatically includes `error_code` in the JSON error response — no route/handler changes needed beyond raising the exception with a code.
- **Frontend — never render `error.message` directly**: Catch blocks must resolve errors through `translateApiError(error, fallbackMessage)` (`@shared/utils`), never `isApiError(error) ? error.message : t(...)`. `translateApiError` looks up `errors.<error_code>` in the locale files, falling back to a generic HTTP-status-based message, then to `fallbackMessage`:
  ```typescript
  } catch (error: unknown) {
    message.error(translateApiError(error, t('items.form.save_error')))
  }
  ```
  If code needs to branch on the specific failure (e.g. show a "force re-run" confirmation), compare `error.errorCode` (e.g. `error.errorCode === 'draw.already_exists'`) — never substring-match `error.message`.
- **New error codes need translations in both locale files**: add `errors.<domain>.<reason>` to `shared.de.json` and `shared.en.json` whenever a new `error_code` is introduced. Reuse an existing code (and thus its translation) if the failure is semantically the same as one that already exists elsewhere.
- **Never show a naked `error.message`, `err.message`, or a hardcoded English fallback string** to the user, in any catch block, anywhere in the frontend — that leaks untranslated backend text.

## 6. Component Folder Structure

The full, machine-checked structure convention (frontend FE-1..7 and backend BE-1..3) lives in [`Docs/documentation/architecture/project-structure.md`](../Docs/documentation/architecture/project-structure.md) and is enforced by `npm run lint:structure` (frontend) and `scripts/check_project_structure.py` (backend). The essentials:

- **Dedicated Directories**: Every UI component (screens, forms, dialogs, etc.) must reside in its own dedicated folder matching the component's name (e.g., `@screens/UserManagementScreen/components/CreateUserModal/`). Hooks, services, and context follow the same rule — each artifact gets its own folder inside its typed group (`hooks/useX/useX.ts`, `services/<domain>/xService/xService.ts`), with a barrel.
- **Component-scoped helpers**: Hooks, column builders and helpers that belong to one component go in `hooks/`, `utils/` or `columns/` subfolders of that component's folder, never as bare files beside the component. See [Component-helper placement](../Docs/documentation/strategy/standards/component-helper-placement.md).
- **Backend test naming**: Backend tests are co-located and named `<Name>_test.py` (e.g. `item_service_test.py` beside `item_service.py`) — never a separate `tests/` directory. (Underscore, not a dot: a dotted `<Name>.test.py` would shadow the sibling module in Python's import system.)
- **Co-located Files**: The directory should contain the component file (`CreateUserModal.tsx`), its corresponding test file (if separate from the screen test, e.g., `CreateUserModal.test.tsx`), style files (`CreateUserModal.styles.ts` if applicable), and a clean export file (`index.ts`).
- **Clean Exports**: The `index.ts` must export the component (and optionally its props type) to keep import paths simple:
  ```typescript
  export { CreateUserModal } from './CreateUserModal'
  export type { CreateUserModalProps } from './CreateUserModal'
  ```

## 7. Projektpraktikum (PP) Team Boundary

- **`App/CustomerPWA/` and `App/Backend/app/features/customer_portal/`** are the PP team's paths, documented in `.github/CODEOWNERS` (informational, no forced review gate).
- **Commit scope for PP-team work is `pwa`** (e.g. `feat(pwa): ...`), not a second scope block — see `Docs/documentation/strategy/pp-team-integration.md`.

## 8. Work Tracking

- Work items are GitHub Issues in this repository (`mueller-schoebel/akt`) and on the org board `mueller-schoebel/projects/1` (<https://github.com/orgs/mueller-schoebel/projects/1>). Jira is not used for new work.
- Security and audit tickets are not public: they live in the private repository `mueller-schoebel/akt-audits`. In public issues, PRs and commits write only `Refs mueller-schoebel/akt-audits#<n>`, without details.
- Conventions: `Docs/documentation/strategy/process/workflows/issue-tracking.md`.
- `human-only` issues are never picked up by agents. Do not add a `[Mensch]` prefix to titles.
- Reference the issue in PR and commit bodies with `Refs #<n>`.

## 9. Skills

- `.agents/skills/` is the source. `.claude/skills/` holds real copies of it, because Claude Code reads that path and git symlinks break on native Windows (`core.symlinks=false` turns them into text files, and the skills silently disappear). `README.md` supports native Windows (Git Bash), so no symlinks.
- Edit skills only in `.agents/skills/`, then run `python3 scripts/sync_skills.py` and commit both. The "PR Checks (dev)" workflow fails when they differ (`--check`).
- Skills that only Claude Code uses live directly in `.claude/skills/` and are listed in `CLAUDE_ONLY` in `scripts/sync_skills.py`.
