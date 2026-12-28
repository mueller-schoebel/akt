import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { findViolations } from './check-hardcoded-colors.js'

function mk(base, rel, body) {
  const p = path.join(base, rel)
  fs.mkdirSync(path.dirname(p), { recursive: true })
  fs.writeFileSync(p, body)
}
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'colors-'))

test('flags hex, rgba, hsl and named colours in components', () => {
  const r = tmp()
  mk(r, 'a/A.styles.ts', "export const s = { color: '#abc' }\n")
  mk(r, 'a/B.tsx', "const x = <div style={{ background: 'rgba(0,0,0,.5)' }} />\n")
  mk(r, 'a/C.ts', "export const s = { backgroundColor: 'white' }\n")
  mk(r, 'a/D.css', '.x { color: hsl(10, 10%, 10%); }\n')
  mk(r, 'a/E.ts', "export const s = { border: '1px solid #D9D9D9' }\n")
  const v = findViolations(r).join('\n')
  for (const f of ['A.styles.ts:1', 'B.tsx:1', 'C.ts:1', 'D.css:1', 'E.ts:1']) assert.match(v, new RegExp(f))
})

test('allows token files, tests, comments, AntD preset tags and explicit opt-out', () => {
  const r = tmp()
  mk(r, 'shared/styles/tokens/colors.ts', "export const c = { a: '#123456' }\n")
  mk(r, 'a/A.test.tsx', "const c = '#ffffff'\n")
  mk(r, 'a/B.ts', "// see PR #430 and #fff\n/* #000000\n   rgba(1,2,3) */\nconst u = 'http://x.y'.length\n")
  mk(r, 'a/C.tsx', '<Tag color="green">x</Tag>\n')
  mk(r, 'a/D.ts', "const c = '#ff0000' // color-literal-ok: chart lib needs literal\n")
  assert.deepEqual(findViolations(r), [])
})
