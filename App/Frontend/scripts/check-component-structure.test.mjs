import test, { after } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { applyExceptions, findViolations } from './check-component-structure.js'

const tmpRoots = []
after(() => {
  for (const d of tmpRoots) fs.rmSync(d, { recursive: true, force: true })
})

function mk(base, rel, body = 'export const x = 1\n') {
  const p = path.join(base, rel)
  fs.mkdirSync(path.dirname(p), { recursive: true })
  fs.writeFileSync(p, body)
}
function tmp() {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'struct-'))
  tmpRoots.push(d)
  return d
}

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

test('flags a stray file sitting directly in a service domain folder', () => {
  const r = tmp()
  mk(r, 'shared/services/customer/customerService/customerService.ts')
  mk(r, 'shared/services/customer/customerService/index.ts')
  mk(r, 'shared/services/customer/strayFile.ts') // FE-5: stray file in domain folder
  mk(r, 'shared/services/customer/index.ts')
  mk(r, 'shared/services/index.ts')
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-5.*customer\/strayFile\.ts/)
})

test('flags a flat, structure-less domain folder under services as a stray file', () => {
  const r = tmp()
  mk(r, 'shared/services/badName/badName.ts') // FE-5: no per-service artifact subfolder
  mk(r, 'shared/services/badName/index.ts')
  mk(r, 'shared/services/index.ts')
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-5.*badName\/badName\.ts/)
})

test('FE-7 flags bare helpers and hook folders directly in a component folder', () => {
  const r = tmp()
  mk(r, 'shared/components/index.ts')
  mk(r, 'shared/components/Foo/Foo.tsx'); mk(r, 'shared/components/Foo/index.ts')
  mk(r, 'shared/components/Foo/Foo.test.tsx'); mk(r, 'shared/components/Foo/Foo.types.ts') // own files: ok
  mk(r, 'shared/components/Foo/useBar.ts')             // FE-7: bare hook
  mk(r, 'shared/components/Foo/getFooColumns.tsx')     // FE-7: bare column builder
  mk(r, 'shared/components/Foo/useBaz/useBaz.ts'); mk(r, 'shared/components/Foo/useBaz/index.ts') // FE-7
  mk(r, 'shared/components/Foo/Sub/Sub.tsx'); mk(r, 'shared/components/Foo/Sub/index.ts')
  mk(r, 'shared/components/Foo/Sub/helper.ts')         // FE-7: nested sub-component helper
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-7 .*Foo\/useBar\.ts/)
  assert.match(v, /FE-7 .*Foo\/getFooColumns\.tsx/)
  assert.match(v, /FE-7 .*Foo\/useBaz: hook folder/)
  assert.match(v, /FE-7 .*Foo\/Sub\/helper\.ts/)
  assert.doesNotMatch(v, /Foo\.(test|types)/)
})

test('FE-7 accepts helpers in hooks/, utils/ and columns/ subfolders', () => {
  const r = tmp()
  mk(r, 'shared/components/index.ts')
  mk(r, 'shared/components/Foo/Foo.tsx'); mk(r, 'shared/components/Foo/index.ts')
  mk(r, 'shared/components/Foo/hooks/index.ts')
  mk(r, 'shared/components/Foo/hooks/useBar/useBar.ts'); mk(r, 'shared/components/Foo/hooks/useBar/index.ts')
  mk(r, 'shared/components/Foo/utils/applyX.ts')
  mk(r, 'shared/components/Foo/columns/index.ts')
  mk(r, 'shared/components/Foo/columns/getFooColumns/getFooColumns.tsx')
  mk(r, 'shared/components/Foo/columns/getFooColumns/index.ts')
  assert.deepEqual(findViolations(r), [])
})

test('columns/ requires per-builder folders named getX', () => {
  const r = tmp()
  mk(r, 'shared/components/Foo/columns/index.ts')
  mk(r, 'shared/components/Foo/columns/getFlat.tsx')               // FE-5: flat column file
  mk(r, 'shared/components/Foo/columns/cols/cols.tsx'); mk(r, 'shared/components/Foo/columns/cols/index.ts') // FE-6
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-5 .*columns\/getFlat\.tsx/)
  assert.match(v, /FE-6 .*columns\/cols: column builder/)
})

// --- AT-339: FE-7 scope (all component folders), allowed contents, exception list ---

test('FE-7 flags loose files in a screen folder but accepts its own, styles and test files', () => {
  const r = tmp()
  mk(r, 'screens/S/S.tsx'); mk(r, 'screens/S/index.ts')
  mk(r, 'screens/S/S.test.tsx'); mk(r, 'screens/S/S.styles.ts')   // own files: ok
  mk(r, 'screens/S/chart.styles.ts'); mk(r, 'screens/S/chart.test.ts') // styles and tests: ok
  mk(r, 'screens/S/handlers.ts')                                  // FE-7: loose helper in screen folder
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-7 screens\/S\/handlers\.ts/)
  assert.doesNotMatch(v, /chart\.|S\.test|S\.styles/)
})

test('FE-7 applies to a root-level component folder such as App/', () => {
  const r = tmp()
  mk(r, 'App/App.tsx'); mk(r, 'App/App.styles.ts'); mk(r, 'App/MainContent.test.tsx')
  mk(r, 'App/tabItems.tsx')                                       // FE-7: loose helper
  mk(r, 'App/MainContent.tsx')                                    // FE-7: loose component
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-7 App\/tabItems\.tsx/)
  assert.match(v, /FE-7 App\/MainContent\.tsx/)
  assert.doesNotMatch(v, /App\.styles|MainContent\.test/)
})

test('FE-7 flags unlisted subfolders and PascalCase folders without their own component file', () => {
  const r = tmp()
  mk(r, 'shared/components/Foo/Foo.tsx'); mk(r, 'shared/components/Foo/index.ts')
  mk(r, 'shared/components/Foo/withX/withX.tsx')                  // FE-7: lowercase, not an allowed folder
  mk(r, 'shared/components/Foo/Helpers/h.ts')                     // FE-7: PascalCase but no Helpers.tsx
  mk(r, 'shared/components/Foo/styles/s.ts')                      // FE-7: styles/ is not an allowed folder
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-7 shared\/components\/Foo\/withX: /)
  assert.match(v, /FE-7 shared\/components\/Foo\/Helpers: /)
  assert.match(v, /FE-7 shared\/components\/Foo\/styles: /)
})

test('FE-7 allows e2e/ only with Playwright specs', () => {
  const r = tmp()
  mk(r, 'screens/S/S.tsx'); mk(r, 'screens/S/index.ts'); mk(r, 'screens/S/e2e/s.spec.ts') // ok
  mk(r, 'screens/T/T.tsx'); mk(r, 'screens/T/index.ts'); mk(r, 'screens/T/e2e/helper.ts')  // FE-7
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-7 screens\/T\/e2e\/helper\.ts/)
  assert.doesNotMatch(v, /screens\/S\/e2e/)
})

test('FE-7 does not treat context artifact folders as component folders', () => {
  const r = tmp()
  mk(r, 'shared/context/index.ts')
  mk(r, 'shared/context/AppContext/AppContext.tsx'); mk(r, 'shared/context/AppContext/index.ts')
  mk(r, 'shared/context/AppContext/useAppContext.ts')            // FE-3 context artifact: not FE-7
  assert.doesNotMatch(findViolations(r).join('\n'), /FE-7/)
})

test('gate: a loose hook in a component folder fails, the hooks/ solution passes', () => {
  const loose = tmp()
  mk(loose, 'shared/components/index.ts')
  mk(loose, 'shared/components/Foo/Foo.tsx'); mk(loose, 'shared/components/Foo/index.ts')
  mk(loose, 'shared/components/Foo/useBar.ts')
  const fixed = tmp()
  mk(fixed, 'shared/components/index.ts')
  mk(fixed, 'shared/components/Foo/Foo.tsx'); mk(fixed, 'shared/components/Foo/index.ts')
  mk(fixed, 'shared/components/Foo/hooks/index.ts')
  mk(fixed, 'shared/components/Foo/hooks/useBar/useBar.ts'); mk(fixed, 'shared/components/Foo/hooks/useBar/index.ts')
  assert.notDeepEqual(applyExceptions(findViolations(loose), [], loose).errors, [])
  assert.deepEqual(applyExceptions(findViolations(fixed), [], fixed).errors, [])
})

function loosePropertyRoot() {
  const r = tmp()
  mk(r, 'screens/S/S.tsx'); mk(r, 'screens/S/index.ts'); mk(r, 'screens/S/handlers.ts')
  return r
}
const entry = (over = {}) => ({ path: 'screens/S/handlers.ts', rule: 'FE-7', reason: 'legacy', ticket: 'AT-339', ...over })

test('exceptions: a listed violation is suppressed and counted', () => {
  const r = loosePropertyRoot()
  const res = applyExceptions(findViolations(r), [entry()], r)
  assert.deepEqual(res.errors, [])
  assert.equal(res.suppressed, 1)
})

test('exceptions: an unlisted violation fails the gate', () => {
  const r = loosePropertyRoot()
  const res = applyExceptions(findViolations(r), [], r)
  assert.match(res.errors.join('\n'), /new violation.*screens\/S\/handlers\.ts/)
})

test('exceptions: an entry whose file no longer exists fails (the list only shrinks)', () => {
  const r = loosePropertyRoot()
  const res = applyExceptions(findViolations(r), [entry({ path: 'screens/S/gone.ts' })], r)
  assert.match(res.errors.join('\n'), /stale exception FE-7 screens\/S\/gone\.ts: file no longer exists/)
})

test('exceptions: an entry whose file still exists but no longer violates fails', () => {
  const r = loosePropertyRoot()
  // index.ts exists and is compliant, so an exception pointing at it is stale.
  const res = applyExceptions(findViolations(r), [entry({ path: 'screens/S/index.ts' })], r)
  assert.match(res.errors.join('\n'), /stale exception FE-7 screens\/S\/index\.ts: no longer violates the rule/)
})

test('exceptions: entries need a reason, a ticket reference, a valid rule and no duplicates', () => {
  const r = loosePropertyRoot()
  const bad = [
    entry({ reason: '' }),
    entry({ ticket: 'TODO' }),
    entry({ rule: 'XX' }),
  ]
  const res = applyExceptions(findViolations(r), bad, r)
  const text = res.errors.join('\n')
  assert.match(text, /invalid exception entry/)
  assert.equal(res.errors.filter((e) => /invalid exception entry/.test(e)).length, 3)
  const dup = applyExceptions(findViolations(r), [entry(), entry()], r)
  assert.match(dup.errors.join('\n'), /duplicate exception: FE-7 screens\/S\/handlers\.ts/)
})

test('exceptions: a GitHub issue reference (#n) is a valid ticket', () => {
  const r = loosePropertyRoot()
  const res = applyExceptions(findViolations(r), [entry({ ticket: '#780' })], r)
  assert.deepEqual(res.errors, [])
  assert.equal(res.suppressed, 1)
})

test('FE-7 flags a <Name>.* helper; only <Name>.types.ts and <Name>.rules.tsx are allowed', () => {
  const r = tmp()
  mk(r, 'shared/components/Foo/Foo.tsx'); mk(r, 'shared/components/Foo/index.ts')
  mk(r, 'shared/components/Foo/Foo.types.ts'); mk(r, 'shared/components/Foo/Foo.rules.tsx') // ok
  mk(r, 'shared/components/Foo/Foo.helpers.ts')                // FE-7: no blanket <Name>.* allowance
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-7 shared\/components\/Foo\/Foo\.helpers\.ts/)
  assert.doesNotMatch(v, /Foo\.(types|rules)/)
})

test('FE-7 honors no STRUCTURE_IGNORE comment and no .structure-ignore marker', () => {
  const r = tmp()
  mk(r, 'screens/S/S.tsx'); mk(r, 'screens/S/index.ts')
  mk(r, 'screens/S/handlers.ts', '// STRUCTURE_IGNORE: legacy\nexport const h = 1\n') // FE-7 still applies
  mk(r, 'screens/T/T.tsx'); mk(r, 'screens/T/index.ts'); mk(r, 'screens/T/loose.ts')
  mk(r, 'screens/T/.structure-ignore')                          // FE-7 still applies
  const v = findViolations(r).join('\n')
  assert.match(v, /FE-7 screens\/S\/handlers\.ts/)
  assert.match(v, /FE-7 screens\/T\/loose\.ts/)
})
