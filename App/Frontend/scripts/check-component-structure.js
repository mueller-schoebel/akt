#!/usr/bin/env node
/**
 * Frontend component/artifact structure checker (FE-1..7).
 *
 * Enforces the co-located, type-grouped structure rules documented in
 * Docs/documentation/architecture/project-structure.md:
 *   - Code-unit groups (components/hooks/services/context) require every
 *     artifact to live in its own folder with an index.ts barrel; the only
 *     bare file allowed directly in the group is index.ts.
 *   - services/ additionally allows one layer of domain subfolders
 *     (services/<domain>/<xService>/), each with its own index.ts barrel.
 *   - Leaf-module groups (utils/types/styles/constants) are not checked for
 *     stray files or per-artifact folders.
 *   - Naming: component folders/files PascalCase, hooks useX, services xService.
 *   - Component folders (FE-7, #780): every PascalCase folder that holds its
 *     own `<Name>.tsx`, anywhere in src/ (components/, screens/, App/), except
 *     context artifact folders. Directly inside it only index.ts, the component's
 *     own `<Name>.tsx`, `<Name>.types.ts` and `<Name>.rules.tsx`, tests
 *     (`*.test.ts(x)`), styles (`*.styles.ts`) and the
 *     subfolders hooks/, utils/, columns/, components/, e2e/ (Playwright specs
 *     only) and PascalCase child component folders. Helpers go in hooks/, utils/
 *     or columns/; any other subfolder is a violation.
 *   - columns/ is a code-unit group: one get*Column(s) folder + barrel each.
 *   - Exceptions: files with `// STRUCTURE_IGNORE:` in their first 5 lines and
 *     directories containing a `.structure-ignore` marker file are skipped for
 *     FE-1..6. FE-7 honors neither marker: its exceptions go only through the list.
 *   - Known, not yet fixed FE-7 violations are listed in component-structure-exceptions.json
 *     (#780). The list may only shrink: an unlisted violation fails, and so does an
 *     entry whose violation is gone or whose file no longer exists.
 *
 * Usage: node scripts/check-component-structure.js (scans src/)
 */

import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import process from 'node:process'

const SKIP = new Set(['node_modules', 'dist', 'build', 'test-results', 'coverage'])
// Code-unit groups require per-artifact folders + barrels (FE-3/FE-5).
// Leaf-module groups (utils/types/styles/constants) are intentionally not
// checked here — flat modules are permitted (see FE-2 in the design doc).
const CODE_UNIT = new Set(['components', 'hooks', 'services', 'context', 'columns'])
const EXCEPTIONS_FILE = 'component-structure-exceptions.json'
// FE-7: subfolders allowed directly inside a component folder. hooks/, utils/,
// columns/ and components/ are validated as groups by the walk. e2e/ holds
// Playwright specs only (playwright.config.ts: testDir src/, testMatch **/*.spec.ts).
const COMPONENT_SUBDIRS = new Set(['hooks', 'utils', 'columns', 'components'])

const isSrc = (f) => /\.(ts|tsx)$/.test(f) && !/\.d\.ts$/.test(f)

function ignored(p) {
  try {
    return fs
      .readFileSync(p, 'utf8')
      .split('\n')
      .slice(0, 5)
      .some((l) => l.includes('STRUCTURE_IGNORE:'))
  } catch {
    return false
  }
}
const dirIgnored = (d) => fs.existsSync(path.join(d, '.structure-ignore'))
const listDirs = (d) =>
  fs
    .readdirSync(d, { withFileTypes: true })
    .filter((e) => e.isDirectory() && !SKIP.has(e.name))
    .map((e) => e.name)
const listFiles = (d) =>
  fs
    .readdirSync(d, { withFileTypes: true })
    .filter((e) => e.isFile())
    .map((e) => e.name)

/**
 * Validate one per-artifact folder (e.g. hooks/useX/, components/Foo/,
 * services/<domain>/xService/).
 *
 * @param {string} dir Absolute path to the artifact folder.
 * @param {string} rel Path relative to the scan root, for reporting.
 * @param {'component'|'hook'|'service'} kind Artifact kind, drives naming rule.
 * @param {string[]} out Violation accumulator.
 */
function checkArtifactFolder(dir, rel, kind, out) {
  if (dirIgnored(dir)) return
  const name = path.basename(dir)
  const files = listFiles(dir).filter((f) => !ignored(path.join(dir, f)))
  // Every file in the folder is individually exempted via STRUCTURE_IGNORE
  // (e.g. a legacy single-file folder) — nothing left to validate.
  if (files.length === 0) return
  const primary = files.find((f) => f === `${name}.ts` || f === `${name}.tsx`)
  if (!primary) out.push(`FE-3 ${rel}: expected ${name}.ts(x) in its own folder`)
  if (!files.includes('index.ts')) out.push(`FE-4 ${rel}: missing index.ts barrel`)
  if (kind === 'component' && !/^[A-Z][A-Za-z0-9]*$/.test(name)) {
    out.push(`FE-6 ${rel}: component folder must be PascalCase`)
  }
  if (kind === 'hook' && !/^use[A-Z][A-Za-z0-9]*$/.test(name)) {
    out.push(`FE-6 ${rel}: hook must be named useX`)
  }
  if (kind === 'service' && !/^[a-z][A-Za-z0-9]*Service$/.test(name)) {
    out.push(`FE-6 ${rel}: service must be named xService`)
  }
  if (kind === 'column' && !/^get[A-Z][A-Za-z0-9]*$/.test(name)) {
    out.push(`FE-6 ${rel}: column builder must be named getX`)
  }
}

/**
 * FE-7 scope: a PascalCase folder that holds its own `<Name>.tsx`. Context
 * artifact folders (context/XContext/) are a separate artifact type (FE-3).
 *
 * @param {string} dir Absolute path of the candidate folder.
 * @param {string} parentName Basename of the parent folder.
 * @returns {boolean} True if the folder is a component folder.
 */
function isComponentFolder(dir, parentName) {
  const name = path.basename(dir)
  return parentName !== 'context' && /^[A-Z]/.test(name) && fs.existsSync(path.join(dir, `${name}.tsx`))
}

/**
 * FE-7: a bare source file in a component folder must be `index.ts`, one of the
 * component's own `<Name>.tsx`, `<Name>.types.ts` or `<Name>.rules.tsx` files, a test
 * (`*.test.ts(x)`) or a styles file (`*.styles.ts`). Any other `<Name>.*` file (e.g.
 * `<Name>.helpers.ts`) is a helper that belongs in hooks/, utils/, columns/ or its own
 * component folder.
 *
 * @param {string} file File name directly inside the component folder.
 * @param {string} name Component folder name.
 * @returns {boolean} True if the file may sit directly in the component folder.
 */
function isAllowedComponentFile(file, name) {
  return (
    file === 'index.ts' ||
    file === `${name}.tsx` ||
    file === `${name}.types.ts` ||
    file === `${name}.rules.tsx` ||
    /\.test\.tsx?$/.test(file) ||
    /\.styles\.ts$/.test(file)
  )
}

/**
 * FE-7: e2e/ inside a component folder may only hold Playwright specs.
 *
 * @param {string} dir Absolute path to the e2e folder.
 * @param {string} rel Path relative to the scan root, for reporting.
 * @param {string[]} out Violation accumulator.
 */
function checkE2eFolder(dir, rel, out) {
  for (const f of listFiles(dir)) {
    if (!/\.spec\.tsx?$/.test(f)) out.push(`FE-7 ${rel}/${f}: e2e/ holds Playwright specs (*.spec.ts(x)) only`)
  }
  for (const s of listDirs(dir)) out.push(`FE-7 ${rel}/${s}: e2e/ has no subfolders`)
}

/**
 * FE-7: validate one subfolder of a component folder. PascalCase child component
 * folders are checked on their own by the walk, so they pass here.
 *
 * @param {string} dir Absolute path to the component folder.
 * @param {string} sub Subfolder name.
 * @param {string} rel Path of the component folder relative to the scan root.
 * @param {string[]} out Violation accumulator.
 */
function checkComponentSubdir(dir, sub, rel, out) {
  const subDir = path.join(dir, sub)
  const subRel = `${rel}/${sub}`
  if (COMPONENT_SUBDIRS.has(sub)) return
  if (sub === 'e2e') {
    checkE2eFolder(subDir, subRel, out)
  } else if (/^use[A-Z]/.test(sub)) {
    out.push(`FE-7 ${subRel}: hook folder belongs under hooks/`)
  } else if (!(/^[A-Z]/.test(sub) && fs.existsSync(path.join(subDir, `${sub}.tsx`)))) {
    out.push(
      `FE-7 ${subRel}: subfolder not allowed in a component folder (allowed: hooks/, utils/, columns/, components/, e2e/ with specs, PascalCase child component folders)`,
    )
  }
}

/**
 * FE-7: validate the contents of a component folder (component-scoped helper
 * placement, see Docs/documentation/strategy/standards/component-helper-placement.md).
 *
 * @param {string} dir Absolute path to the component folder.
 * @param {string} rel Path relative to the scan root, for reporting.
 * @param {string[]} out Violation accumulator.
 */
function checkComponentContents(dir, rel, out) {
  const name = path.basename(dir)
  for (const f of listFiles(dir)) {
    if (!isSrc(f) || isAllowedComponentFile(f, name)) continue
    out.push(
      `FE-7 ${rel}/${f}: bare file in a component folder — move to hooks/, utils/, columns/ or its own component folder`,
    )
  }
  for (const sub of listDirs(dir)) checkComponentSubdir(dir, sub, rel, out)
}

/**
 * Validate a code-unit group folder (components/hooks/services/context):
 * flags stray bare files (FE-5), missing group barrel (FE-4), and recurses
 * into per-artifact (or, for services, per-domain) subfolders.
 *
 * @param {string} dir Absolute path to the group folder.
 * @param {string} rel Path relative to the scan root, for reporting.
 * @param {string} group Group folder name (components/hooks/services/context).
 * @param {string[]} out Violation accumulator.
 */
// Known complexity hotspot (cognitive 32 > the AT-194 threshold of 30): structure-check
// tooling script, not app code. `fallow health --complexity` flags it; `fallow audit`
// (the CI gate) is diff-scoped and won't, so this is left as a follow-up rather than an
// inline suppression, which `fallow audit` would flag as stale since it never sees the
// underlying finding.
function checkCodeUnitGroup(dir, rel, group, out) {
  if (dirIgnored(dir)) return
  if (!fs.existsSync(path.join(dir, 'index.ts'))) out.push(`FE-4 ${rel}: group missing index.ts`)
  for (const f of listFiles(dir)) {
    const fp = path.join(dir, f)
    if (f === 'index.ts' || ignored(fp)) continue
    if (isSrc(f)) out.push(`FE-5 ${rel}/${f}: put in its own artifact folder`)
  }
  const kind = { components: 'component', hooks: 'hook', services: 'service', columns: 'column' }[group] ?? 'component'
  for (const sub of listDirs(dir)) {
    const subDir = path.join(dir, sub)
    const subRel = `${rel}/${sub}`
    if (dirIgnored(subDir)) continue
    if (group === 'services') {
      // Domain folder (1b): must have index.ts, contains xService artifact folders.
      if (!fs.existsSync(path.join(subDir, 'index.ts'))) out.push(`FE-4 ${subRel}: service domain missing index.ts`)
      // FE-5 applies one level deeper too: the only bare file allowed
      // directly in a domain folder is index.ts — everything else must be
      // inside a per-service artifact subfolder.
      for (const f of listFiles(subDir)) {
        const fp = path.join(subDir, f)
        if (f === 'index.ts' || ignored(fp)) continue
        if (isSrc(f)) out.push(`FE-5 ${subRel}/${f}: put in its own artifact folder`)
      }
      for (const svc of listDirs(subDir)) {
        checkArtifactFolder(path.join(subDir, svc), `${subRel}/${svc}`, 'service', out)
      }
    } else {
      checkArtifactFolder(subDir, subRel, kind, out)
    }
  }
}

/**
 * Recursively scan a directory tree and collect all FE-1..7 structure
 * violations.
 *
 * @param {string} root Absolute path to the directory to scan (e.g. src/).
 * @returns {string[]} Sorted, de-duplicated list of violation strings, each
 *   formatted as `"<RULE-ID> <relpath>: <msg>"`.
 */
export function findViolations(root) {
  const out = []
  const walk = (dir) => {
    for (const name of listDirs(dir)) {
      const d = path.join(dir, name)
      const rel = path.relative(root, d)
      if (CODE_UNIT.has(name)) {
        checkCodeUnitGroup(d, rel, name, out)
      }
      if (isComponentFolder(d, path.basename(dir))) checkComponentContents(d, rel, out)
      walk(d)
    }
  }
  walk(root)
  return [...new Set(out)].sort()
}

/**
 * Load the committed exception list (AT-339).
 *
 * @param {string} file Absolute path to component-structure-exceptions.json.
 * @returns {object[]} The entries, each with path, rule, reason and ticket.
 */
export function loadExceptions(file) {
  const data = JSON.parse(fs.readFileSync(file, 'utf8'))
  if (!Array.isArray(data.exceptions)) throw new Error(`${file}: expected an "exceptions" array`)
  return data.exceptions
}

/**
 * Apply the exception list to the violations found by findViolations(). A listed
 * violation is suppressed. An unlisted violation, an invalid or duplicate entry,
 * and a stale entry (its violation is gone, or its file no longer exists) are
 * errors, so the list can only shrink.
 *
 * @param {string[]} violations Output of findViolations().
 * @param {object[]} entries Exception entries: {path, rule, reason, ticket}.
 * @param {string} root Absolute path to src/, used to tell a moved file from a fixed one.
 * @returns {{errors: string[], suppressed: number}} Gate errors and the number of suppressed violations.
 */
export function applyExceptions(violations, entries, root) {
  const errors = []
  const seen = new Set()
  const covered = new Set()
  for (const raw of entries) {
    const e = raw ?? {}
    const valid =
      typeof e.path === 'string' &&
      e.path.length > 0 &&
      /^FE-\d+$/.test(e.rule ?? '') &&
      typeof e.reason === 'string' &&
      e.reason.trim().length > 0 &&
      /^(#\d+|AT-\d+)$/.test(e.ticket ?? '')
    if (!valid) {
      errors.push(`invalid exception entry (needs path, rule FE-n, reason, ticket #n or AT-n): ${JSON.stringify(e)}`)
      continue
    }
    const key = `${e.rule} ${e.path}`
    if (seen.has(key)) errors.push(`duplicate exception: ${key}`)
    seen.add(key)
    const hits = violations.filter((v) => v.startsWith(`${key}: `))
    if (hits.length === 0) {
      const why = fs.existsSync(path.join(root, e.path)) ? 'no longer violates the rule' : 'file no longer exists'
      errors.push(`stale exception ${key}: ${why} — remove the entry`)
    }
    for (const h of hits) covered.add(h)
  }
  for (const v of violations) {
    if (!covered.has(v)) errors.push(`new violation (not in ${EXCEPTIONS_FILE}): ${v}`)
  }
  return { errors, suppressed: covered.size }
}

function main() {
  const here = path.dirname(fileURLToPath(import.meta.url))
  const root = path.resolve(here, '..', 'src')
  const entries = loadExceptions(path.join(here, EXCEPTIONS_FILE))
  const { errors, suppressed } = applyExceptions(findViolations(root), entries, root)
  if (errors.length) {
    console.error('❌ Component/structure violations (frontend):\n  ' + errors.join('\n  '))
    process.exit(1)
  }
  console.log(`✅ Frontend component structure OK (${suppressed} listed exception(s) in ${EXCEPTIONS_FILE}).`)
}
if (import.meta.url === `file://${process.argv[1]}`) main()
