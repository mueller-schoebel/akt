#!/usr/bin/env node
/**
 * Enforce Docs/ structure rules (DOC-1..3). See
 * Docs/documentation/specs/platform/structure/2026-08-12-docs-structure-design.md.
 *
 * - DOC-1: at most 5 `.md` files directly in any directory under Docs/.
 * - DOC-2: at most 5 direct subdirectories in any directory under Docs/.
 * - DOC-3: all directory and file names under Docs/ are kebab-case.
 * - Exceptions: a `.docs-structure-ignore` file in a directory exempts it
 *   from DOC-1/DOC-2 (not DOC-3). README.md, NOTICE.md, and DOD-*.md are
 *   exempt from DOC-3 naming.
 */
import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'
import process from 'process'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const DOCS_ROOT = path.join(__dirname, '../../../Docs')
const MAX_SIBLINGS = 5

const KEBAB_RE = /^[a-z0-9]+(-[a-z0-9]+)*$/
const NAME_EXCEPTIONS = new Set(['README.md', 'NOTICE.md'])
const DOD_RE = /^DOD-[a-z0-9-]+\.md$/

function isIgnored(dir) {
  return fs.existsSync(path.join(dir, '.docs-structure-ignore'))
}

function checkNaming(name, relPath, isDir, out) {
  if (!isDir && (NAME_EXCEPTIONS.has(name) || DOD_RE.test(name))) return
  const stem = isDir ? name : name.replace(/\.md$/, '')
  if (!KEBAB_RE.test(stem)) {
    out.push(`DOC-3 ${relPath}: rename to kebab-case`)
  }
}

function walk(dir, root, out) {
  const entries = fs.readdirSync(dir, { withFileTypes: true })
  const files = entries.filter((e) => e.isFile() && e.name.endsWith('.md'))
  const dirs = entries.filter((e) => e.isDirectory())
  const relDir = path.relative(root, dir) || '.'

  for (const f of files) checkNaming(f.name, path.join(relDir, f.name), false, out)
  for (const d of dirs) checkNaming(d.name, path.join(relDir, d.name), true, out)

  if (!isIgnored(dir)) {
    if (files.length > MAX_SIBLINGS) {
      out.push(`DOC-1 ${relDir}: ${files.length} files, max ${MAX_SIBLINGS}`)
    }
    if (dirs.length > MAX_SIBLINGS) {
      out.push(`DOC-2 ${relDir}: ${dirs.length} folders, max ${MAX_SIBLINGS}`)
    }
  }

  for (const d of dirs) walk(path.join(dir, d.name), root, out)
}

export function findViolations(root) {
  const out = []
  walk(root, root, out)
  return out.sort()
}

function main() {
  const violations = findViolations(DOCS_ROOT)
  if (violations.length > 0) {
    console.log('❌ Docs structure violations:\n  ' + violations.join('\n  '))
    process.exitCode = 1
    return
  }
  console.log('✅ Docs structure OK.')
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main()
}
