# Project Structure Formalization & Enforcement — Design

**Date:** 2026-08-08
**Branch:** `chore/formalize-project-structure`
**Status:** Approved design, pending implementation plan

## Purpose

The repo already follows a co-located, feature-based structure (AGENTS.md §6,
tickets AT-79/92/93), but the conventions live as prose and are not machine-
checked, so they drift (e.g. missing `index.ts` barrels, a hook sitting loose
under `components/`). This work **formalizes** the structure rules into a single
authoritative document and **enforces** them with two CI-gating check scripts —
one per language tier — mirroring the existing `check_*` script family
(`check_file_lengths.py`, `check-i18n-keys.js`, `check_error_code_translations.py`).

It also carries out the resulting restructuring so the checks pass, which
subsumes ticket **AT-163** ("test file rename").

## Scope

- **Frontend** (`App/Frontend/src`) — full component/artifact structure, **including
  `src/shared/`**.
- **Backend** (`App/Backend/app`) — test-file naming + co-location + feature layout
  (already largely satisfied; the check cements it).

Non-goals: no max-sibling-folder limit (evaluated and rejected — the canonical
`shared/` type groups (~9), `shared/services/` (13 domains) and `screens/` (8) are
natural flat collections; an arbitrary count gate would force artificial
bucketing and fight the co-location goal). No requirement that every source file
have a test (only that tests, where they exist, are co-located and named per
convention).

## Structure rules (the single source of truth)

### Frontend (`App/Frontend/src`)

The layout is recursive and type-grouped: artifacts are grouped by **type** into
canonical folders, and each artifact lives in its **own folder** with an
`index.ts` barrel.

- **FE-1 — Component folder.** A React component lives in its own PascalCase
  folder: `<Name>/<Name>.tsx` + `<Name>/index.ts`. Co-located when present:
  `<Name>.test.tsx`, `<Name>.styles.ts`. Additional private sub-files of the same
  component (e.g. `<Name>Fields.tsx`) may live in that folder.
- **FE-2 — Typed group folders.** Non-component artifacts are grouped by type into
  the canonical set already used under `shared/`: `components/`, `hooks/`,
  `services/`, `context/`, `utils/`, `types/`, `styles/`, `constants/`.
  These split into two classes:
  - **Code-unit groups** — `components/`, `hooks/`, `services/`, `context/`:
    per-artifact folders required (FE-3, FE-5 apply).
  - **Leaf-module groups** — `utils/`, `types/`, `styles/`, `constants/`: flat
    modules are allowed (e.g. `constants/api.ts`, `utils/formatDate.ts`) with a
    co-located `<name>.test.ts` when tested and a group `index.ts` barrel.
    Per-artifact folders are *permitted* here but **not required**, so tiny leaf
    modules are not forced into their own folders. FE-5 does not apply to these.
- **FE-3 — Per-artifact folders (code-unit groups).** Inside a code-unit group, each
  artifact has its own folder + barrel: `hooks/useX/useX.ts` (+ `index.ts`, +
  co-located `useX.test.ts`), `services/<domain>/xService/xService.ts` (+
  `index.ts`, \+ `.test.ts`), `context/XContext/XContext.tsx` (+ `index.ts`, +
  its co-located `useX.ts` hook).
  - **Services keep their domain grouping** (variant 1b): a domain folder groups
    related services, and each service still gets its own folder inside it —
    `services/customer/customerService/customerService.ts`,
    `services/customer/winningNumberService/winningNumberService.ts`,
    plus a domain-level `services/customer/index.ts` barrel.
- **FE-4 — Barrels.** Every code-unit artifact folder **and** every group/domain
  folder has an `index.ts` that re-exports its public surface.
- **FE-5 — No stray files (code-unit groups only).** Inside a code-unit group
  (`components/`, `hooks/`, `services/`, `context/`) the only bare file allowed is
  `index.ts`; every other `.ts`/`.tsx` must live in an artifact subfolder. Does
  not apply to leaf-module groups (`utils/`, `types/`, `styles/`, `constants/`).
- **FE-6 — Naming.** Component = PascalCase folder+file with a default/named React
  export; hook = `useX` (camelCase); service = `xService`; test =
  `<artifact>.test.ts(x)` co-located; styles = `<artifact>.styles.ts`.

Screens (`screens/<Screen>/`) are components under FE-1 and already comply (each
has `index.ts`). A screen's local `components/`, `hooks/`, `services/` follow
FE-2..6 exactly as `shared/` does.

### Backend (`App/Backend/app`)

Already largely satisfied; the check cements it and the one naming change is
carried out now.

- **BE-1 — Test files** are named `<Name>_test.py` and live **next to** the module
  they test (no separate `tests/` directory). This replaces the current
  `test_*.py` convention and **resolves AT-163**. Requires configuring pytest
  `python_files = *_test.py`.
  - **Naming note (revised during implementation):** the original design proposed
    a dotted `<Name>.test.py` to mirror the frontend `<Name>.test.tsx`. That is
    unworkable in Python: a dotted filename makes the import system treat `<Name>`
    as a package, shadowing the real sibling module `<Name>.py` and breaking the
    test's own `import <Name>` (confirmed under `--import-mode=importlib`; 45/53
    files failed). The underscore form `<Name>_test.py` is a valid, collision-free
    module name and is the adopted convention.
- **BE-2 — Feature layout.** Feature code lives under
  `app/features/<feature>/{api,domain}/`; cross-cutting code under `app/core/…`.
  The check validates the shape *inside* `app/features/` (each feature exposes
  `api/` and/or `domain/`); it does not forbid other established top-level
  packages under `app/` (`core/`, `api_models/`), which stay as-is unless a later
  ticket moves them.
- **BE-3 — Packages.** Every Python package directory has an `__init__.py`.

### Exceptions

Documented, deliberate deviations are opted out with a marker in the first 5
lines of the file (analogous to `MAX_LINES_IGNORE`):

- Frontend: `// STRUCTURE_IGNORE: <reason>`
- Backend: `# STRUCTURE_IGNORE: <reason>`

## The checkers (tooling — approach A)

Two focused scripts, language-appropriate, matching the existing `check_*` family
in style (grouped `❌` output, non-zero exit on any violation):

- **`App/Backend/scripts/check_project_structure.py`** — enforces BE-1..3. Honors
  `# STRUCTURE_IGNORE`.
- **`App/Frontend/scripts/check-component-structure.js`** — enforces FE-1..6
  (services domain-grouping per 1b). Honors `// STRUCTURE_IGNORE`.

**Wiring:** one new step each in `make lint` (backend `Makefile` lint target and
the frontend `lint` script) and in `.github/workflows/tests.yml` (alongside the
"Documentation & Types Validation" jobs), exactly as `check_file_lengths` /
`check-i18n-keys` are wired. The structure check becomes a hard CI gate.

## Rollout

Per the agreed sequencing — land the checker first, then fix what it flags:

1. **Commit 1 (checker + doc):** both check scripts, the authoritative convention
   doc at `Docs/documentation/architecture/project-structure.md`, the AGENTS.md §6
   reconcile (drop the incorrect `module_test.py`, state `<Name>.test.py` /
   `<Name>.test.tsx`), pytest `python_files = *.test.py`, and the `make lint` + CI
   wiring. The check is intentionally **red** against the current tree at this point.
2. **Backend fixes:** rename all 53 `test_*.py` → `<Name>_test.py` (e.g.
   `test_item_service.py` → `item_service_test.py`); verify pytest still discovers
   and all tests pass. Closes AT-163.
3. **Frontend fixes:** move hooks and services (including under `shared/`) into
   per-artifact folders, add missing `index.ts` barrels, relocate the stray hook
   (`useUserTableColumns.tsx`) into a `hooks/useUserTableColumns/` folder, and
   update **all imports**. Keep `tsc`, ESLint, the test suite and the build green.

Each step is verified locally (structure check + `make lint` + tests + build)
before the next. End state: the structure check is green and part of the pipeline.

## Verification

- New scripts are exercised against the repo: red before the fixes, green after.
- Backend: `pytest` collects and passes the renamed suite.
- Frontend: `tsc --noEmit`, `npm run lint`, `npm run test:run`, and `vite build`
  all pass after the restructuring.
- Full CI on the branch is green before opening a PR.

## Risks / notes

- The frontend restructuring touches many files (imports across ~18 hooks + ~29
  service files + barrels). Mitigation: do it in small, verifiable steps (per
  group / per screen), running `tsc` + tests after each.
- Renaming backend test files is low-risk once `python_files` is set, but must be
  a single atomic step so no test is silently un-collected.
- The checker must be lenient enough not to false-positive on the canonical
  `shared/` type folders and on component sub-files (FE-1) and domain grouping
  (FE-3, 1b).
