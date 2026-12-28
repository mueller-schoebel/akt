# Project Structure Formalization & Enforcement — Implementation Plan

<!-- MAX_LINES_IGNORE: task-by-task implementation ledger, kept as one file for traceability -->

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Formalize the repo's co-located, feature-based structure into two CI-gating check scripts and bring the codebase into compliance (including renaming backend tests to `<Name>.test.py`).

**Architecture:** Two focused checkers matching the existing `check_*` family — `check_project_structure.py` (backend, Python) and `check-component-structure.js` (frontend, Node) — each TDD'd against small fixture trees, then wired into `make lint` + `tests.yml`. The checkers land first (intentionally red), then migration tasks make the tree pass.

**Tech Stack:** Python 3.13 (stdlib `os`/`pathlib`/`re`), Node 22 (stdlib `fs`/`path`), pytest, ESLint, Vite/Vitest.

## Global Constraints

- Design spec: `Docs/documentation/specs/platform/structure/2026-08-08-project-structure-design.md` — the authoritative rule set (FE-1..6, BE-1..3). Copy rule IDs verbatim into script output.
- Branch: `chore/formalize-project-structure` (off `dev`). Never commit to `dev`/`main`.
- No Co-Authored-By trailer in commits.
- Commit scope = affected component (`feat(ci)`, `refactor(frontend)`, `chore(backend)`, `docs(structure)`); ticket refs in body. Backend test rename closes **AT-163**.
- Exception marker: `# STRUCTURE_IGNORE: <reason>` (backend) / `// STRUCTURE_IGNORE: <reason>` (frontend), matched in the file's first 5 lines, analogous to `MAX_LINES_IGNORE`.
- Checkers exit non-zero on any violation and print `❌` + a grouped list (match `scripts/check_file_lengths.py` output style).
- Scope: `App/Backend/app` and `App/Frontend/src` (incl. `src/shared/`). Excluded from walks: `node_modules`, `__pycache__`, `.mypy_cache`, `dist`, `build`, `venv`, `test-results`, `.playwright-mcp`.

---

### Task 1: Backend structure checker

**Files:**

- Create: `App/Backend/scripts/check_project_structure.py`
- Test: `App/Backend/scripts/check_project_structure.test.py`

**Interfaces:**

- Produces: `find_violations(root: Path) -> list[str]` (each string = `"<RULE-ID> <relpath>: <msg>"`); `main() -> int` (0 clean, 1 violations). CLI: `python scripts/check_project_structure.py` scans `app/`.
- Rules enforced:
  - **BE-1**: no file matching `test_*.py` (must be `<name>.test.py`); no directory named `tests` or `__tests__` anywhere under `app/`.
  - **BE-2**: under `app/features/`, no `.py` file other than `__init__.py` sits directly in a *feature-leaf* dir — modules must live under an `api/` or `domain/` subfolder. (A feature-leaf is a dir under `features/` that contains `.py` modules; grouping dirs like `tombola/`, `membership/` that contain only sub-packages are not leaves.)
  - **BE-3**: every dir under `app/` containing a `.py` file also contains `__init__.py`.
  - Files whose first 5 lines contain `# STRUCTURE_IGNORE:` are skipped for all rules.

- [ ] **Step 1: Write the failing test** (fixtures built in a `tmp_path` tree)

```python
# App/Backend/scripts/check_project_structure.test.py
import importlib.util, pathlib, sys

_spec = importlib.util.spec_from_file_location(
    "cps", pathlib.Path(__file__).with_name("check_project_structure.py")
)
cps = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(cps)


def _mk(base, rel, body="x = 1\n"):
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body)
    return p


def test_flags_old_test_naming_and_tests_dir(tmp_path):
    app = tmp_path / "app"
    _mk(app, "features/item/domain/__init__.py", "")
    _mk(app, "features/item/domain/item_service.py")
    _mk(app, "features/item/domain/test_item_service.py")  # BE-1: old naming
    _mk(app, "features/item/domain/item_service.test.py")  # ok
    _mk(app, "features/item/tests/extra.test.py")           # BE-1: tests dir
    v = "\n".join(cps.find_violations(app))
    assert "BE-1" in v and "test_item_service.py" in v
    assert "tests" in v


def test_flags_module_outside_api_domain_and_missing_init(tmp_path):
    app = tmp_path / "app"
    _mk(app, "features/draw/__init__.py", "")
    _mk(app, "features/draw/draw_service.py")   # BE-2: not under api/ or domain/
    _mk(app, "features/draw/domain/model.py")   # BE-3: dir has .py, no __init__
    v = "\n".join(cps.find_violations(app))
    assert "BE-2" in v and "draw_service.py" in v
    assert "BE-3" in v and "domain" in v


def test_clean_tree_and_ignore_marker(tmp_path):
    app = tmp_path / "app"
    _mk(app, "features/item/__init__.py", "")
    _mk(app, "features/item/domain/__init__.py", "")
    _mk(app, "features/item/domain/item_service.py")
    _mk(app, "features/item/domain/item_service.test.py")
    _mk(app, "core/__init__.py", "")
    _mk(app, "legacy/test_old.py", "# STRUCTURE_IGNORE: legacy\nx = 1\n")  # skipped
    assert cps.find_violations(app) == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd App/Backend && venv/bin/python -m pytest scripts/check_project_structure.test.py -v`
Expected: FAIL (module/function not found).

- [ ] **Step 3: Write minimal implementation**

```python
# App/Backend/scripts/check_project_structure.py
"""Enforce backend project-structure rules (BE-1..3). See
Docs/Documentation/Specs/2026-08-08-project-structure-design.md.
"""
from __future__ import annotations
import re, sys
from pathlib import Path

SKIP = {"__pycache__", ".mypy_cache", "venv", "build", "dist"}
IGNORE = re.compile(r"STRUCTURE_IGNORE:")


def _ignored(p: Path) -> bool:
    try:
        head = p.read_text(errors="ignore").splitlines()[:5]
    except OSError:
        return False
    return any(IGNORE.search(line) for line in head)


def find_violations(root: Path) -> list[str]:
    out: list[str] = []
    py = [p for p in root.rglob("*.py") if not (SKIP & set(p.relative_to(root).parts))]
    for p in py:
        if _ignored(p):
            continue
        rel = p.relative_to(root)
        if p.name.startswith("test_") and p.name.endswith(".py"):
            out.append(f"BE-1 app/{rel}: rename to <name>.test.py")
    for d in root.rglob("*"):
        if d.is_dir() and d.name in {"tests", "__tests__"} and not (SKIP & set(d.relative_to(root).parts)):
            out.append(f"BE-1 app/{d.relative_to(root)}: no separate tests/ dir (co-locate)")
    features = root / "features"
    if features.is_dir():
        for d in features.rglob("*"):
            if not d.is_dir() or (SKIP & set(d.relative_to(root).parts)):
                continue
            mods = [f for f in d.glob("*.py") if f.name != "__init__.py"]
            if mods and d.name not in {"api", "domain"} and d.parent != features.parent:
                # feature-leaf holding modules directly
                if not any(part in {"api", "domain"} for part in d.relative_to(features).parts):
                    for f in mods:
                        if not _ignored(f):
                            out.append(f"BE-2 app/{f.relative_to(root)}: move under api/ or domain/")
    for d in root.rglob("*"):
        if not d.is_dir() or (SKIP & set(d.relative_to(root).parts)):
            continue
        if any(f.suffix == ".py" for f in d.glob("*.py")) and not (d / "__init__.py").exists():
            out.append(f"BE-3 app/{d.relative_to(root)}: missing __init__.py")
    return sorted(set(out))


def main() -> int:
    root = Path(__file__).resolve().parent.parent / "app"
    v = find_violations(root)
    if v:
        print("❌ Project structure violations (backend):\n  " + "\n  ".join(v))
        return 1
    print("✅ Backend project structure OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd App/Backend && venv/bin/python -m pytest scripts/check_project_structure.test.py -v`
Expected: PASS (3 tests). Note: `check_project_structure.test.py` itself must be excluded from the checker's own BE-1 scan of `app/` — it lives in `scripts/`, not `app/`, so it is out of scope. Good.

- [ ] **Step 5: Commit**

```bash
git add App/Backend/scripts/check_project_structure.py App/Backend/scripts/check_project_structure.test.py
git commit -m "feat(ci): add backend project-structure checker (BE-1..3)"
```

---

### Task 2: Wire backend checker into make lint + CI

**Files:**

- Modify: `App/Backend/Makefile` (lint target)
- Modify: `.github/workflows/tests.yml` (backend lint job)

**Interfaces:**

- Consumes: `App/Backend/scripts/check_project_structure.py` from Task 1.

- [ ] **Step 1: Add a lint sub-step** — in `App/Backend/Makefile`, in the `lint` recipe (which already runs `check_file_lengths.py`), add a line running the structure checker via the same `$(PYTHON)`:

<!-- markdownlint-disable MD010 -->

```make
	$(PYTHON) scripts/check_project_structure.py
```

<!-- markdownlint-enable MD010 -->

- [ ] **Step 2: Add the CI step** — in `.github/workflows/tests.yml`, in the backend lint/docstring job (near the `check_file_lengths`/`mypy` steps), add:

```yaml
      - name: Check backend project structure
        if: matrix.layer == 'backend'
        working-directory: App/Backend
        run: python scripts/check_project_structure.py
```

- [ ] **Step 3: Verify locally** — Run: `cd App/Backend && venv/bin/python scripts/check_project_structure.py`
Expected: exits 1 with BE-1 violations (the 53 current `test_*.py` files) — this is the intentional red state until Task 6.

- [ ] **Step 4: Commit**

```bash
git add App/Backend/Makefile .github/workflows/tests.yml
git commit -m "ci: gate backend project-structure check in make lint + CI"
```

---

### Task 3: Frontend structure checker

**Files:**

- Create: `App/Frontend/scripts/check-component-structure.js`
- Test: `App/Frontend/scripts/check-component-structure.test.mjs`

**Interfaces:**

- Produces: `findViolations(root)` → array of `"<RULE-ID> <relpath>: <msg>"`; process exit 1 on violations. CLI scans `src/`.
- Group folders = dirs named `components|hooks|services|context|utils|types|styles|constants`.
- Code-unit groups = `components|hooks|services|context`. Leaf-module groups = `utils|types|styles|constants`.
- Rules:
  - **FE-3/FE-5** (code-unit groups): the only bare file allowed directly in the group is `index.ts`; every other `.ts/.tsx` must be inside an artifact subfolder. **Exception — `services/`:** a `services/` group may contain *domain* subfolders (1b); the per-artifact-folder rule applies one level deeper (`services/<domain>/<xService>/`).
  - **FE-1/FE-3** (artifact folder): a subfolder `<Name>/` under a code-unit group (or under a service domain) must contain a primary file matching the folder name (`<Name>.tsx`/`.ts`) and an `index.ts`.
  - **FE-4**: code-unit artifact folders and group/domain folders contain `index.ts`.
  - **FE-6** naming: component folder+file PascalCase; hook folder+file `useX`; service folder+file `xService`. Test files `<artifact>.test.ts(x)`, styles `<artifact>.styles.ts`.
  - Files with `// STRUCTURE_IGNORE:` in the first 5 lines and dirs containing a `.structure-ignore` marker file are skipped.

- [ ] **Step 1: Write the failing test**

```js
// App/Frontend/scripts/check-component-structure.test.mjs
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { findViolations } from './check-component-structure.js'

function mk(base, rel, body = 'export const x = 1\n') {
  const p = path.join(base, rel)
  fs.mkdirSync(path.dirname(p), { recursive: true })
  fs.writeFileSync(p, body)
}
function tmp() { return fs.mkdtempSync(path.join(os.tmpdir(), 'struct-')) }

test('flags stray hook file and missing index.ts', () => {
  const r = tmp()
  mk(r, 'screens/S/hooks/useX.ts')                 // FE-5: stray in code-unit group
  mk(r, 'screens/S/components/Foo/Foo.tsx')        // FE-4: folder missing index.ts
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-5.*useX\.ts/)
  assert.match(v, /FE-4.*Foo/)
})

test('accepts per-artifact folders and service domain grouping', () => {
  const r = tmp()
  mk(r, 'shared/hooks/useX/useX.ts'); mk(r, 'shared/hooks/useX/index.ts')
  mk(r, 'shared/hooks/index.ts')
  mk(r, 'shared/services/customer/customerService/customerService.ts')
  mk(r, 'shared/services/customer/customerService/index.ts')
  mk(r, 'shared/services/customer/index.ts')
  mk(r, 'shared/services/index.ts')
  mk(r, 'shared/utils/formatDate.ts'); mk(r, 'shared/utils/index.ts') // leaf: flat ok
  assert.deepEqual(findViolations(r), [])
})

test('flags naming and honors ignore marker', () => {
  const r = tmp()
  mk(r, 'shared/hooks/badname/badname.ts'); mk(r, 'shared/hooks/badname/index.ts') // FE-6: not useX
  mk(r, 'shared/hooks/useSkip/whatever.ts', '// STRUCTURE_IGNORE: legacy\n')
  mk(r, 'shared/hooks/index.ts')
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-6.*badname/)
  assert.doesNotMatch(v, /useSkip/)
})
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd App/Frontend && node --test scripts/check-component-structure.test.mjs`
Expected: FAIL (module not found).

- [ ] **Step 3: Write minimal implementation**

```js
// App/Frontend/scripts/check-component-structure.js
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SKIP = new Set(['node_modules', 'dist', 'build', 'test-results', 'coverage'])
const CODE_UNIT = new Set(['components', 'hooks', 'services', 'context'])
const LEAF = new Set(['utils', 'types', 'styles', 'constants'])
const GROUP = new Set([...CODE_UNIT, ...LEAF])

const isSrc = (f) => /\.(ts|tsx)$/.test(f) && !/\.d\.ts$/.test(f)
const isTest = (f) => /\.test\.(ts|tsx)$/.test(f)
const isStyle = (f) => /\.styles\.ts$/.test(f)

function ignored(p) {
  try {
    return fs.readFileSync(p, 'utf8').split('\n').slice(0, 5).some((l) => l.includes('STRUCTURE_IGNORE:'))
  } catch { return false }
}
const dirIgnored = (d) => fs.existsSync(path.join(d, '.structure-ignore'))
const listDirs = (d) => fs.readdirSync(d, { withFileTypes: true }).filter((e) => e.isDirectory() && !SKIP.has(e.name)).map((e) => e.name)
const listFiles = (d) => fs.readdirSync(d, { withFileTypes: true }).filter((e) => e.isFile()).map((e) => e.name)

// Validate one per-artifact folder (kind: 'component'|'hook'|'service')
function checkArtifactFolder(dir, rel, kind, out) {
  if (dirIgnored(dir)) return
  const name = path.basename(dir)
  const files = listFiles(dir)
  const primary = files.find((f) => f === `${name}.ts` || f === `${name}.tsx`)
  if (!primary) out.push(`FE-3 ${rel}: expected ${name}.ts(x) in its own folder`)
  if (!files.includes('index.ts')) out.push(`FE-4 ${rel}: missing index.ts barrel`)
  if (kind === 'component' && !/^[A-Z][A-Za-z0-9]*$/.test(name)) out.push(`FE-6 ${rel}: component folder must be PascalCase`)
  if (kind === 'hook' && !/^use[A-Z][A-Za-z0-9]*$/.test(name)) out.push(`FE-6 ${rel}: hook must be named useX`)
  if (kind === 'service' && !/^[a-z][A-Za-z0-9]*Service$/.test(name)) out.push(`FE-6 ${rel}: service must be named xService`)
}

function checkCodeUnitGroup(dir, rel, group, out) {
  if (dirIgnored(dir)) return
  if (!fs.existsSync(path.join(dir, 'index.ts'))) out.push(`FE-4 ${rel}: group missing index.ts`)
  for (const f of listFiles(dir)) {
    const fp = path.join(dir, f)
    if (f === 'index.ts' || ignored(fp)) continue
    if (isSrc(f)) out.push(`FE-5 ${rel}/${f}: put in its own artifact folder`)
  }
  const kind = group === 'components' ? 'component' : group === 'hooks' ? 'hook' : group === 'services' ? 'service' : 'component'
  for (const sub of listDirs(dir)) {
    const subDir = path.join(dir, sub); const subRel = `${rel}/${sub}`
    if (group === 'services') {
      // domain folder (1b): must have index.ts, contains xService artifact folders
      if (!fs.existsSync(path.join(subDir, 'index.ts')) && !dirIgnored(subDir)) out.push(`FE-4 ${subRel}: service domain missing index.ts`)
      for (const svc of listDirs(subDir)) checkArtifactFolder(path.join(subDir, svc), `${subRel}/${svc}`, 'service', out)
    } else {
      checkArtifactFolder(subDir, subRel, kind, out)
    }
  }
}

export function findViolations(root) {
  const out = []
  const walk = (dir) => {
    for (const name of listDirs(dir)) {
      const d = path.join(dir, name)
      const rel = path.relative(root, d)
      if (GROUP.has(name) && CODE_UNIT.has(name)) checkCodeUnitGroup(d, rel, name, out)
      walk(d)
    }
  }
  walk(root)
  return [...new Set(out)].sort()
}

function main() {
  const here = path.dirname(fileURLToPath(import.meta.url))
  const root = path.resolve(here, '..', 'src')
  const v = findViolations(root)
  if (v.length) { console.error('❌ Component/structure violations (frontend):\n  ' + v.join('\n  ')); process.exit(1) }
  console.log('✅ Frontend component structure OK.')
}
if (import.meta.url === `file://${process.argv[1]}`) main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd App/Frontend && node --test scripts/check-component-structure.test.mjs`
Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
git add App/Frontend/scripts/check-component-structure.js App/Frontend/scripts/check-component-structure.test.mjs
git commit -m "feat(ci): add frontend component-structure checker (FE-1..6)"
```

---

### Task 4: Wire frontend checker into lint + CI

**Files:**

- Modify: `App/Frontend/package.json` (scripts)
- Modify: `.github/workflows/tests.yml` (frontend lint job)

**Interfaces:**

- Consumes: `check-component-structure.js` from Task 3.

- [ ] **Step 1: Add npm scripts** — add `"lint:structure": "node scripts/check-component-structure.js"` and append `&& npm run lint:structure` to the existing `"lint"` script.

- [ ] **Step 2: Add CI step** — in `tests.yml`, in the frontend lint job (alongside `lint:docs`/`lint:i18n`), add:

```yaml
      - name: Check component structure
        working-directory: App/Frontend
        run: npm run lint:structure
```

- [ ] **Step 3: Verify locally** — Run: `cd App/Frontend && npm run lint:structure`
Expected: exits 1 (missing `index.ts` barrels + stray hook) — intentional red until the frontend migration tasks.

- [ ] **Step 4: Commit**

```bash
git add App/Frontend/package.json .github/workflows/tests.yml
git commit -m "ci: gate frontend component-structure check in lint + CI"
```

---

### Task 5: Convention doc + AGENTS reconcile + pytest config

**Files:**

- Create: `Docs/Documentation/Architecture/project-structure.md`
- Modify: `.agents/AGENTS.md` (§6)
- Modify: `App/Backend/pytest.ini` (or `pyproject.toml [tool.pytest.ini_options]`) — set `python_files`

**Interfaces:** none (documentation + config only).

- [ ] **Step 1: Write the convention doc** — `Docs/Documentation/Architecture/project-structure.md` restating FE-1..6 and BE-1..3 verbatim from the design spec, with a concrete example tree for both tiers and the `STRUCTURE_IGNORE` marker. Keep under 200 lines (or add `<!-- MAX_LINES_IGNORE -->`).

- [ ] **Step 2: Reconcile AGENTS.md §6** — replace any `module_test.py` reference with `<Name>.test.py` (backend) / `<Name>.test.tsx` (frontend); add a one-line pointer to `Docs/Documentation/Architecture/project-structure.md` as the source of truth and note the enforcing scripts.

- [ ] **Step 3: Configure pytest** — set `python_files = *.test.py` in `App/Backend/pytest.ini`. Verify current suite is NOT collected under the new pattern yet (files still `test_*.py`): `cd App/Backend && venv/bin/python -m pytest --collect-only -q | tail -3` → expect ~0 tests collected (confirms the pattern switch; Task 6 renames files to restore collection).

- [ ] **Step 4: Verify docs lint** — Run: `cd App/Frontend && npm run lint:docs` → Expected: pass.

- [ ] **Step 5: Commit** (completes the "checker + doc" landing; structure checks are now red by design)

```bash
git add Docs/Documentation/Architecture/project-structure.md .agents/AGENTS.md App/Backend/pytest.ini
git commit -m "docs(structure): authoritative convention doc + pytest python_files=*.test.py"
```

---

### Task 6: Backend migration — rename tests to `<Name>.test.py`

**Files:** all `App/Backend/app/**/test_*.py` (53 files) → `<Name>.test.py`.

**Interfaces:** makes `check_project_structure.py` BE-1 pass and restores pytest collection.

- [ ] **Step 1: Rename via git mv** — run a one-off transform (each `test_X.py` → `X.test.py`):

```bash
cd App/Backend
find app -name 'test_*.py' -not -path '*/__pycache__/*' | while read f; do
  d=$(dirname "$f"); b=$(basename "$f" .py); new="${b#test_}.test.py"
  git mv "$f" "$d/$new"
done
```

- [ ] **Step 2: Fix any intra-suite imports** — search for modules importing test helpers by old name: `grep -rn "import test_\|from .*test_" app --include='*.py' | grep -v __pycache__`. Update any hits (most tests import from source modules, not each other, so expect few/none).

- [ ] **Step 3: Verify collection + structure** — Run: `cd App/Backend && venv/bin/python -m pytest --collect-only -q | tail -3` (expect the full suite collected again) and `venv/bin/python scripts/check_project_structure.py` (expect `✅ Backend project structure OK.`).

- [ ] **Step 4: Run the suite** (against the isolated Postgres per project test setup) — Run: `venv/bin/python -m pytest -q` → Expected: same pass count as before the rename.

- [ ] **Step 5: Commit**

```bash
git add -A App/Backend/app
git commit -m "refactor(backend): rename tests to <Name>.test.py (co-located)" -m "Closes AT-163. pytest python_files already switched to *.test.py."
```

---

### Task 7: Frontend migration — add missing component `index.ts` barrels

**Files:** each component folder under a `components/` group that lacks `index.ts` (the ~8 found: `components/ExportButton`, `EntityList`, `YearSelector`, `Tabs/Welcome`, `CustomerManagementScreen/components/{CustomerList,WinningNumberForm,CustomerForm}`, `ItemManagementScreen/components/BlockList`, and any surfaced by the checker).

- [ ] **Step 1: List offenders** — Run: `cd App/Frontend && npm run lint:structure 2>&1 | grep FE-4` to get the authoritative current list.

- [ ] **Step 2: Add a barrel per folder** — for each `<Name>/` create `<Name>/index.ts`:

```ts
export * from './<Name>'
export { default } from './<Name>'   // only if the component has a default export; otherwise omit
```

Match the component's export style (named vs default) — check `<Name>.tsx` first.

- [ ] **Step 3: Verify** — Run: `cd App/Frontend && npx tsc --noEmit` and `npm run lint:structure 2>&1 | grep FE-4 || echo "no FE-4"`.

- [ ] **Step 4: Commit**

```bash
git add App/Frontend/src
git commit -m "refactor(frontend): add missing component index.ts barrels (FE-4)"
```

---

### Task 8: Frontend migration — hooks into per-artifact folders

**Files:** all `useX.ts(x)` under a `hooks/` group or stray under a code-unit group (incl. `shared/hooks/*`, `screens/**/components/**/useX`, the stray `UserManagementScreen/components/useUserTableColumns.tsx`).

- [ ] **Step 1: List hook offenders** — Run: `cd App/Frontend && npm run lint:structure 2>&1 | grep -E 'FE-5|FE-3' | grep -i hook` plus `find src -path '*/hooks/*.ts*' -maxdepth <n>` to enumerate.

- [ ] **Step 2: Move each hook into its own folder + barrel** — for `hooks/useX.ts`:

```bash
cd App/Frontend/src/.../hooks
mkdir useX && git mv useX.ts useX/useX.ts
[ -f useX.test.ts ] && git mv useX.test.ts useX/useX.test.ts
printf "export * from './useX'\n" > useX/index.ts
```

For a **stray** hook under `components/` (e.g. `useUserTableColumns.tsx`), first create a `hooks/` group beside `components/` and move it to `hooks/useUserTableColumns/useUserTableColumns.tsx` + `index.ts`; ensure the enclosing `hooks/` has an `index.ts` barrel re-exporting each hook.

- [ ] **Step 3: Update imports** — for each moved hook, update importers: `grep -rn "from '.*<oldPath>'" src` and repoint to the group barrel (`from '.../hooks'`) or the hook folder. Prefer importing from the nearest barrel.

- [ ] **Step 4: Verify** — Run: `npx tsc --noEmit` and `npm run lint:structure 2>&1 | grep -i hook || echo "hooks clean"`.

- [ ] **Step 5: Commit**

```bash
git add App/Frontend/src
git commit -m "refactor(frontend): move hooks into per-artifact folders (FE-3/5)"
```

---

### Task 9: Frontend migration — services into per-artifact folders (domain-grouped)

**Files:** all `xService.ts` under `shared/services/<domain>/` (~29 across ~14 domains).

- [ ] **Step 1: List service offenders** — Run: `cd App/Frontend && npm run lint:structure 2>&1 | grep -iE 'service'`.

- [ ] **Step 2: Move each service into its own folder inside its domain** — for `services/customer/customerService.ts`:

```bash
cd App/Frontend/src/shared/services/customer
mkdir customerService && git mv customerService.ts customerService/customerService.ts
[ -f customerService.test.ts ] && git mv customerService.test.ts customerService/customerService.test.ts
printf "export * from './customerService'\n" > customerService/index.ts
```

Keep the domain `index.ts` (update it to re-export from the new sub-barrels). Domains with a single service still get the per-service folder.

- [ ] **Step 3: Update imports + domain barrels** — repoint importers to the domain barrel (`from '@shared/services/customer'`) where possible; update each `services/<domain>/index.ts` to `export * from './xService'`.

- [ ] **Step 4: Verify** — Run: `npx tsc --noEmit` and `npm run lint:structure 2>&1 | grep -iE 'service' || echo "services clean"`.

- [ ] **Step 5: Commit**

```bash
git add App/Frontend/src
git commit -m "refactor(frontend): services into per-artifact folders, domain grouping kept (FE-3)"
```

---

### Task 10: Green the whole structure gate + full verification

**Files:** any remaining stragglers surfaced by the checker (context/, group barrels).

- [ ] **Step 1: Run both checkers** — Run: `cd App/Backend && venv/bin/python scripts/check_project_structure.py` and `cd App/Frontend && npm run lint:structure`. Fix any remaining reported items (add missing group/context `index.ts`, or add a `STRUCTURE_IGNORE` marker with a documented reason for any genuine, agreed exception).

- [ ] **Step 2: Full frontend verification** — Run: `cd App/Frontend && npx tsc --noEmit && npm run lint && npm run test:run && npm run build`. All must pass.

- [ ] **Step 3: Full backend verification** — Run: `cd App/Backend && make lint && venv/bin/python -m pytest -q`. All must pass.

- [ ] **Step 4: Commit any stragglers**

```bash
git add -A
git commit -m "refactor(structure): final structure-gate green (barrels, exceptions)"
```

- [ ] **Step 5: Push + watch CI** — `git push -u origin chore/formalize-project-structure`, then confirm the CI Pipeline for the branch is green before opening a PR to `dev`.

---

## Self-Review

**Spec coverage:** FE-1..6 → Tasks 3 (checker), 7/8/9/10 (compliance). BE-1..3 → Tasks 1 (checker), 6/10 (compliance). Checkers + wiring → Tasks 1–4. Doc + AGENTS reconcile + pytest config → Task 5. Backend rename / AT-163 → Task 6. `STRUCTURE_IGNORE` → implemented in Tasks 1 & 3, used in Task 10. `shared/` scope, services 1b, leaf-vs-code-unit split → encoded in the Task 3 checker + Tasks 8/9. No max-sibling rule → correctly absent. All covered.

**Placeholder scan:** none — every step has concrete commands/code. The barrel snippet in Task 7 notes the default-vs-named decision explicitly.

**Type/name consistency:** `find_violations`/`main` (backend) and `findViolations`/`main` (frontend) used consistently across tasks; rule IDs `BE-1..3`/`FE-1..6` consistent with the design spec; group-folder sets defined once in Task 3 and reused.
