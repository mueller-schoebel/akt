# Project Structure

The authoritative, machine-checked convention for how code is organized in this
repository. Two CI-gating scripts enforce it — one per language tier — so the
rules below are not just guidance, they are verified on every push:

- Frontend: `App/Frontend/scripts/check-component-structure.js` (`npm run lint:structure`)
- Backend: `App/Backend/scripts/check_project_structure.py` (`python scripts/check_project_structure.py`)

Both run in `make lint` and in `.github/workflows/tests.yml`. A violation fails
the build. The original design rationale lives in
[Specs/2026-08-08-project-structure-design.md](../specs/platform/structure/2026-08-08-project-structure-design.md).

## Guiding principles

1. **Co-location.** A unit of code and everything that belongs to it — its test,
   its styles, its barrel — live together in one folder, not scattered across
   parallel `tests/` or `styles/` trees.
2. **Type-grouped, then per-artifact.** Artifacts are grouped by type
   (`components/`, `hooks/`, `services/`, …); inside a code-unit group each
   artifact gets its own folder with a barrel.
3. **Domain-first.** Features are placed by business domain (`customer`, `prize`,
   `draw`), not by tech layer.
4. **One source of truth.** State and logic are owned by a single module; the
   structure makes that ownership visible.

## Frontend (`App/Frontend/src`)

The layout is recursive and type-grouped. The same rules apply under `src/shared/`
and inside every `screens/<Screen>/` subtree.

### FE-1 — Component folder

A React component lives in its own PascalCase folder:

- `<Name>/<Name>.tsx` + `<Name>/index.ts` (barrel)
- Co-located when present: `<Name>.test.tsx`, `<Name>.styles.ts`
- Additional files of the same component named `<Name>.*` (e.g.
  `<Name>.types.ts`, `<Name>.<variant>.test.tsx`) may live in that folder.
  Sub-components get their own folder (e.g. `<Name>/<Name>Fields/`), helpers
  go in subfolders (FE-7).

Screens (`screens/<Screen>/`) are components under FE-1 and already comply.

### FE-2 — Typed group folders

Non-component artifacts are grouped by type into the canonical set:
`components/`, `hooks/`, `services/`, `context/`, `utils/`, `types/`, `styles/`,
`constants/`. These split into two classes:

- **Code-unit groups** — `components/`, `hooks/`, `services/`, `context/`:
  per-artifact folders are **required** (FE-3 and FE-5 apply).
- **Leaf-module groups** — `utils/`, `types/`, `styles/`, `constants/`: flat
  modules are allowed (e.g. `constants/api.ts`, `utils/formatDate.ts`) with a
  co-located `<name>.test.ts` when tested and a group `index.ts`. Per-artifact
  folders are permitted but not required, so tiny leaf modules are not forced
  into their own folders. **FE-5 does not apply here.**

### FE-3 — Per-artifact folders (code-unit groups)

Inside a code-unit group each artifact has its own folder + barrel:

- Hook: `hooks/useX/useX.ts` (+ `index.ts`, + co-located `useX.test.ts`)
- Context: `context/XContext/XContext.tsx` (+ `index.ts`, + its co-located `useX.ts`)
- Service: services keep their **domain grouping** (variant 1b) — a domain folder
  groups related services and each service still gets its own folder inside it:
  - `services/customer/customerService/customerService.ts`
  - `services/customer/winningNumberService/winningNumberService.ts`
  - plus a domain-level `services/customer/index.ts` barrel

### FE-4 — Barrels

Every code-unit artifact folder **and** every group/domain folder has an
`index.ts` that re-exports its public surface.

### FE-5 — No stray files (code-unit groups only)

Inside a code-unit group (`components/`, `hooks/`, `services/`, `context/`) the
only bare file allowed is `index.ts`; every other `.ts`/`.tsx` must live in an
artifact subfolder. Does **not** apply to leaf-module groups.

### FE-6 — Naming

- Component: PascalCase folder + file with a React export
- Hook: `useX` (camelCase)
- Service: `xService`
- Column builder: `getX` (in `columns/`, see FE-7)
- Test: `<artifact>.test.ts(x)`, co-located
- Styles: `<artifact>.styles.ts`

### FE-7 — Component-scoped helpers

A component folder is any PascalCase folder that holds its own `<Name>.tsx`, anywhere
in `src/` (`components/`, `screens/`, `App/`). Context artifact folders (`context/XContext/`,
FE-3) are not component folders. Directly inside a component folder the only bare
`.ts`/`.tsx` files are `index.ts`, the component's own `<Name>.tsx`, `<Name>.types.ts` and
`<Name>.rules.tsx`, tests (`*.test.ts(x)`) and styles (`*.styles.ts`). The only allowed subfolders are `hooks/`,
`utils/`, `columns/`, `components/`, `e2e/` (Playwright specs only) and PascalCase child
component folders. Hooks go in `hooks/useX/`, column builders in `columns/getX/`
(`columns/` is a code-unit group), other helpers in `utils/`. Hook folders directly in a
component folder are not allowed. The reason for each allowed item is in the placement
decision. See
[component-helper placement](../strategy/standards/component-helper-placement.md).

## Backend (`App/Backend/app`)

### BE-1 — Test files

Tests are named `<Name>_test.py` (e.g. `item_service_test.py` beside
`item_service.py`) and live **next to** the module they test — no separate
`tests/` directory. pytest is configured with `python_files = *_test.py` and
`--import-mode=importlib` (so same-named tests in different packages don't
clash).

The frontend uses a dotted suffix (`<Name>.test.tsx`); the backend deliberately
uses an underscore instead of a dot. A Python filename with a dot
(`<Name>.test.py`) makes the import system treat `<Name>` as a package, which
**shadows** the real sibling module `<Name>.py` and breaks the test's own
`import <Name>`. The underscore keeps a valid, collision-free module name.

### BE-2 — Feature layout

Feature code lives under `app/features/<feature>/{api,domain}/`; cross-cutting
code under `app/core/…`. The check validates the shape *inside* `app/features/`
(each feature exposes `api/` and/or `domain/`); it does not forbid other
established top-level packages under `app/` (`core/`, `api_models/`).

### BE-3 — Packages

Every Python package directory (any directory containing `.py` files) has an
`__init__.py`.

## Exceptions

Documented, deliberate deviations are opted out with a marker in the **first 5
lines** of the file (analogous to `MAX_LINES_IGNORE`):

- Frontend: `// STRUCTURE_IGNORE: <reason>`
- Backend: `# STRUCTURE_IGNORE: <reason>`

A frontend directory may also carry a `.structure-ignore` file to exempt the
directory itself from FE-1..6.

FE-7 honors neither marker. Its known, not yet fixed violations are listed in
`App/Frontend/scripts/component-structure-exceptions.json` (one entry per file or folder,
with a reason and a ticket, `#n` or `AT-n`). The list may only shrink: an unlisted violation fails the gate,
and so does an entry whose violation is gone or whose file was removed.

## When you add code

- New component → its own PascalCase folder + `index.ts` (FE-1). See the
  extract-atomic-components skill for the mechanics.
- New hook/service/context → its own folder inside the right code-unit group,
  with a barrel (FE-3, FE-4). Services go under their domain folder (1b).
- New leaf util/type/constant → a flat module in the group is fine (FE-2); add a
  group `index.ts` if the group doesn't have one.
- New backend module with tests → co-locate `<Name>_test.py` beside it (BE-1);
  make sure the package has `__init__.py` (BE-3).

Run `make lint` (or the two `lint:structure` / `check_project_structure.py`
commands directly) before pushing to catch violations locally.
