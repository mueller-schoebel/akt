#!/usr/bin/env node
/**
 * Frontend architecture-boundary checker (AT-196).
 *
 * Enforces one rule: a screen must not deep-import another screen's
 * internals (`@screens/Other/components/...`) — only that screen's own
 * public barrel (`@screens/Other` or `@screens/Other/index`) is a valid
 * cross-screen import. Reaching past a screen's barrel couples two screens'
 * internal file layouts together, defeating the point of having a barrel.
 *
 * CustomerPWA/customer_portal isolation is not checked here: CustomerPWA is
 * a separate npm workspace with its own tsconfig and no path aliases
 * crossing into App/Frontend (verified — nothing to enforce, it's already
 * structurally impossible via module resolution).
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import process from 'node:process'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const SRC = path.join(__dirname, '..', 'src', 'screens')
const SKIP = new Set(['node_modules', 'dist', 'build', 'coverage'])
const isSrc = (f) => /\.(ts|tsx)$/.test(f) && !f.endsWith('.d.ts')
const IMPORT_RE = /from ['"]@screens\/([^/'"]+)([^'"]*)['"]/g

function walk(dir, out) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (SKIP.has(entry.name)) continue
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) walk(full, out)
    else if (isSrc(entry.name)) out.push(full)
  }
}

function findViolations() {
  const files = []
  walk(SRC, files)
  const violations = []

  for (const file of files) {
    if (file.includes('.test.')) continue
    const rel = path.relative(path.join(__dirname, '..'), file)
    const ownScreen = path.relative(SRC, file).split(path.sep)[0]
    const content = fs.readFileSync(file, 'utf8')
    let match
    while ((match = IMPORT_RE.exec(content))) {
      const [, importedScreen, rest] = match
      if (importedScreen === ownScreen) continue
      if (rest === '' || rest === '/index') continue
      violations.push(`${rel}: deep-imports @screens/${importedScreen}${rest} — import only its barrel`)
    }
  }
  return violations.sort()
}

function main() {
  const violations = findViolations()
  if (violations.length > 0) {
    console.error('❌ Architecture boundary violations (frontend):\n  ' + violations.join('\n  '))
    process.exit(1)
  }
  console.log('✅ Frontend architecture boundaries OK.')
}

main()
