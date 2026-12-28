#!/usr/bin/env node
/**
 * Hardcoded-color checker (AT-290).
 *
 * Colour literals (hex, rgb[a], hsl[a], CSS named colours in style
 * properties) may only live in the token files under `src/shared/styles/tokens/`.
 * Everything else must read `theme.colors.*` / `theme.shadows.*` so a palette
 * swap (Mint-Warm refresh, dark mode) is a one-file change.
 *
 * Deliberately NOT flagged (documented exceptions):
 *  - Ant Design preset names in JSX props (`<Tag color="green">`): they are
 *    palette keys resolved by Ant Design, not colour values.
 *  - Test files (`*.test.*`).
 *  - Comments (stripped before scanning).
 * A single line can be exempted with a trailing `// color-literal-ok: <reason>`
 * (reason mandatory); use only for values that cannot come from a token
 * (e.g. a chart/export library requiring a literal).
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import process from 'node:process'

const TOKEN_DIR = path.join('shared', 'styles', 'tokens')
const SKIP = new Set(['node_modules', 'dist', 'build', 'coverage'])
const isScanned = (f) => /\.(ts|tsx|css)$/.test(f) && !f.endsWith('.d.ts') && !/\.test\./.test(f)

const HEX_RE = /#[0-9a-fA-F]{8}\b|#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3,4}\b/
const FUNC_RE = /\b(?:rgba?|hsla?)\(/
const NAMED = 'white|black|red|green|blue|yellow|orange|purple|pink|gray|grey|silver|gold|navy|teal'
const NAMED_RE = new RegExp(
  `\\b(?:color|background|backgroundColor|borderColor|fill|stroke)\\s*:\\s*['"\`](?:${NAMED})['"\`]`,
  'i'
)
const OK_RE = /color-literal-ok:\s*\S+/

function stripComments(line, state) {
  let out = ''
  let i = 0
  while (i < line.length) {
    if (state.block) {
      const end = line.indexOf('*/', i)
      if (end === -1) return out
      state.block = false
      i = end + 2
    } else if (line.startsWith('/*', i)) {
      state.block = true
      i += 2
    } else if (line.startsWith('//', i) && line[i - 1] !== ':') {
      return out
    } else {
      out += line[i++]
    }
  }
  return out
}

function walk(dir, out) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (SKIP.has(entry.name)) continue
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) walk(full, out)
    else if (isScanned(entry.name)) out.push(full)
  }
}

/**
 * Scan `root` (the `src` directory) for colour literals outside token files.
 * @param {string} root - absolute path of the src directory
 * @returns {string[]} sorted violation messages
 */
export function findViolations(root) {
  const files = []
  walk(root, files)
  const out = []
  for (const file of files) {
    const rel = path.relative(root, file)
    if (rel.startsWith(TOKEN_DIR + path.sep)) continue
    const state = { block: false }
    fs.readFileSync(file, 'utf8')
      .split('\n')
      .forEach((raw, idx) => {
        const code = stripComments(raw, state)
        if (OK_RE.test(raw)) return
        if (HEX_RE.test(code) || FUNC_RE.test(code) || NAMED_RE.test(code)) {
          out.push(`${rel}:${idx + 1}: hardcoded colour literal — use theme.colors.* (${code.trim().slice(0, 80)})`)
        }
      })
  }
  return out.sort()
}

function main() {
  const here = path.dirname(fileURLToPath(import.meta.url))
  const v = findViolations(path.resolve(here, '..', 'src'))
  if (v.length) {
    console.error('❌ Hardcoded colours outside token files (AT-290):\n  ' + v.join('\n  '))
    process.exit(1)
  }
  console.log('✅ No hardcoded colours outside token files.')
}
if (import.meta.url === `file://${process.argv[1]}`) main()
