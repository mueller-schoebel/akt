# Placement of Component-Scoped Helpers (Frontend)

**Decision (2026-10-22):** Hooks, column builders and other helpers that belong to exactly one component live in
subfolders of that component's folder, grouped the same way as the project's top-level groups. Bare helper files
directly inside a component folder are not allowed.

## Rule

Inside a component folder (for example `components/<Name>/` or `screens/<Screen>/`, see Scope):

- The component itself stays in its own folder, as before (`<Name>/<Name>.tsx`, `index.ts`, tests, styles).
- Hooks go in `hooks/` and follow the code-unit rule: `hooks/useX/useX.ts` with its own `index.ts`.
- Other non-component helpers go in `utils/` as flat leaf modules (`utils/applyAssignmentUpdate.ts`), with a
  co-located `<name>.test.ts` when tested.
- Column builders (`get*Columns.tsx`) go in `columns/<name>/` as an artifact folder with a barrel, because they
  return JSX. Flat column files are not allowed.
- A helper used by more than one component moves to the nearest common `components/` or `hooks/` group of the
  screen, not into a component folder.

Examples (moved in AT-352):

| Current file | Target |
|---|---|
| `screens/DrawScreen/components/DrawResults/getDrawAssignmentColumns.tsx` | `screens/DrawScreen/components/DrawResults/columns/getDrawAssignmentColumns/` |
| `screens/DrawScreen/components/DrawResults/useDrawAssignmentsFilter.ts` | `screens/DrawScreen/components/DrawResults/hooks/useDrawAssignmentsFilter/` |
| `screens/DrawScreen/components/DrawResults/applyAssignmentUpdate.ts` | `screens/DrawScreen/components/DrawResults/utils/applyAssignmentUpdate.ts` |

## Allowed contents of a component folder (FE-7)

Anything not in this table fails `npm run lint:structure`. Each row is allowed for the reason given.

| Allowed | Reason |
|---|---|
| `index.ts`, `<Name>.tsx` | The barrel and the component itself (FE-1, FE-4). |
| `<Name>.tsx`, `<Name>.types.ts`, `<Name>.rules.tsx` | The component's own files under these three names only; the name shows the owner. `RegisterForm.rules.tsx` (Ant Design form rules) is the existing `.rules` case. Any other `<Name>.*` file, e.g. `<Name>.helpers.ts`, is a helper and fails. |
| `*.test.ts(x)` | Tests stay next to the code they cover. Any name is accepted, so a test of a helper can stay beside it until the helper moves. |
| `*.styles.ts` | Style definitions without logic. Shared style parts may use the generic name. |
| `hooks/` | Hooks as artifact folders `hooks/useX/` with a barrel (code-unit group, FE-3). |
| `utils/` | Non-component helpers as flat leaf modules (FE-2). |
| `columns/` | Column builders `columns/getX/`; they return JSX, so they are not flat files (code-unit group). |
| `components/` | Sub-components as nested code-unit group `components/<Child>/`. |
| `<Child>/` with `<Child>.tsx` | Child component folder, checked by the same rules as any component folder. |
| `e2e/` with `*.spec.ts(x)` only | Playwright specs of the screen. `playwright.config.ts` collects `**/*.spec.ts` under `src/`, so the specs must live there; `e2e/` keeps them next to the screen. Used by App, AuthScreen, CustomerManagementScreen and DrawScreen. |

Not allowed, because no case in the repo needs it: `types/`, `constants/`, `styles/` or `lib/` folders in a
component folder. Such files go to `<Name>.types.ts`, `utils/` or their own component folder.

## Why

The project already separates code-unit groups (per-artifact folders required) from leaf-module groups (flat
modules allowed) in [`project-structure.md`](../../architecture/project-structure.md). A helper inside a component
folder was in neither group, so the rule had no answer. This decision gives it one: the component folder gets the
same two group types as the top level.

## Enforcement

- Gate: `npm run lint:structure`, part of `npm run lint` and therefore of pre-push and the PR check. It runs the
  checker `App/Frontend/scripts/check-component-structure.js` and its unit tests
  `App/Frontend/scripts/check-component-structure.test.mjs` (`node:test`, run by `lint:structure`; vitest excludes
  `scripts/` by design).
- FE-7 covers every component folder in `src/` since #780. Until then it covered only folders under `components/`
  (gated since AT-352), which let helpers in `screens/<Screen>/` and in `App/` through.
- FE-7 honors neither the `STRUCTURE_IGNORE` comment nor the `.structure-ignore` marker. Known violations are listed,
  not fixed, in `App/Frontend/scripts/component-structure-exceptions.json`. Each entry has a reason and a ticket: #1086
  (App/ files), #1089 (withActionTooltips). The list may only shrink: a new
  violation fails the gate, and so does an entry whose violation is gone.
- The rule rests on audit finding F-4 of trial 2 (`audit-reports/archive/2026-10-22-tech-debt-trial-2.md`, the same
  finding as F-3 of trial 1). The flat files named there were moved in AT-352; open cases are in the exception list.

## Scope

Applies to every component folder in `App/Frontend/src/`: a PascalCase folder with its own `<Name>.tsx`, as FE-7 in
the project-structure rules. Context artifact folders (`context/XContext/`) are excluded, because they are a separate
artifact type (FE-3).
