import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { findViolations } from './check-docs-structure.js'

function mk(base, rel, body = '# Doc\n') {
  const p = path.join(base, rel)
  fs.mkdirSync(path.dirname(p), { recursive: true })
  fs.writeFileSync(p, body)
}
function tmp() { return fs.mkdtempSync(path.join(os.tmpdir(), 'docs-struct-')) }

test('flags more than 5 files in a directory', () => {
  const r = tmp()
  for (let i = 1; i <= 6; i++) mk(r, `topic/doc-${i}.md`)
  const v = findViolations(r).join('\n')
  assert.match(v, /DOC-1 topic: 6 files, max 5/)
})

test('flags more than 5 subfolders in a directory', () => {
  const r = tmp()
  for (let i = 1; i <= 6; i++) mk(r, `area/sub-${i}/doc.md`)
  const v = findViolations(r).join('\n')
  assert.match(v, /DOC-2 area: 6 folders, max 5/)
})

test('flags PascalCase directory and file names', () => {
  const r = tmp()
  mk(r, 'MyTopic/SomeDoc.md')
  const v = findViolations(r).join('\n')
  assert.match(v, /DOC-3 MyTopic: rename to kebab-case/)
  assert.match(v, /DOC-3 MyTopic\/SomeDoc\.md: rename to kebab-case/)
})

test('exempts README.md, NOTICE.md, and DOD-*.md from naming', () => {
  const r = tmp()
  mk(r, 'topic/README.md')
  mk(r, 'topic/NOTICE.md')
  mk(r, 'topic/DOD-backend.md')
  assert.deepEqual(findViolations(r), [])
})

test('accepts a clean kebab-case tree within limits', () => {
  const r = tmp()
  mk(r, 'topic-one/doc-a.md')
  mk(r, 'topic-one/doc-b.md')
  mk(r, 'topic-one/sub-area/doc-c.md')
  assert.deepEqual(findViolations(r), [])
})

test('honors .docs-structure-ignore for DOC-1/DOC-2 but not DOC-3', () => {
  const r = tmp()
  for (let i = 1; i <= 7; i++) mk(r, `Legacy/doc-${i}.md`)
  mk(r, 'Legacy/.docs-structure-ignore', 'grandfathered dump, see TICKET-123\n')
  const v = findViolations(r)
  assert.ok(!v.some((line) => line.startsWith('DOC-1')))
  assert.ok(!v.some((line) => line.startsWith('DOC-2')))
  assert.ok(v.some((line) => line.startsWith('DOC-3 Legacy:')))
})
