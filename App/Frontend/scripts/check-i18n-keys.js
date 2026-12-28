#!/usr/bin/env node
/**
 * Script to check for missing and unused i18n translation keys.
 *
 * "Missing": a literal t('...')/t("...") call or helpKey="..." usage in source whose key doesn't
 * exist in shared.de.json.
 * "Unused": a key defined in shared.de.json that appears as no string
 * literal anywhere in source, except allowlisted dynamic-key prefixes.
 *
 * Usage: node scripts/check-i18n-keys.js
 */

import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'
import process from 'process'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const SRC_DIR = path.join(__dirname, '../src')
const LOCALE_FILE = path.join(__dirname, '../src/shared/i18n/locales/shared.de.json')

// Reached only via template-literal key construction (t(`errors.${code}`),
// t(`users.roles.${role}`), t(`dashboard.fulfillment.status.${status}`),
// t(`users.permissions.features.${feature}`), t(`legal.${document}Title`)) —
// a direct t('...') scan can never see these, so they're exempt from "unused"
// reporting.
const DYNAMIC_KEY_PREFIXES = [
  'errors.',
  'users.roles.',
  'dashboard.fulfillment.status.',
  'users.permissions.features.',
  'users.permissions.levels.',
  'legal.',
]

function walkDir(dir, callback) {
  const files = fs.readdirSync(dir)
  files.forEach((file) => {
    const filePath = path.join(dir, file)
    const stat = fs.statSync(filePath)
    if (stat.isDirectory()) {
      walkDir(filePath, callback)
    } else if (stat.isFile() && /\.(ts|tsx)$/.test(file)) {
      callback(filePath)
    }
  })
}

function flattenKeys(obj, prefix = '') {
  const keys = new Set()
  for (const [key, value] of Object.entries(obj)) {
    const keyPath = prefix ? `${prefix}.${key}` : key
    if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
      for (const nested of flattenKeys(value, keyPath)) keys.add(nested)
    } else {
      keys.add(keyPath)
    }
  }
  return keys
}

function findTCallKeys(content, filePath) {
  const keys = new Set()
  const re = /\bt\(\s*(['"])((?:(?!\1).)+)\1/g
  let match
  while ((match = re.exec(content)) !== null) {
    keys.add(match[2])
  }
  // Literal help keys (AT-296): <HelpTooltip helpKey="help.screen.element" /> are looked up like
  // t() keys. Mirrors extractHelpKeys() in src/shared/i18n/helpKeys (which also checks en + format).
  if (/\.test\.tsx?$/.test(filePath)) return keys // tests use synthetic keys
  const helpRe = /\bhelpKey\s*(?:=|:)\s*\{?\s*(['"`])((?:(?!\1).)+)\1/g
  const code = content.replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '')
  while ((match = helpRe.exec(code)) !== null) {
    keys.add(match[2])
  }
  return keys
}

function findAllStringLiterals(content) {
  const literals = new Set()
  const re = /(['"])((?:(?!\1).)+)\1/g
  let match
  while ((match = re.exec(content)) !== null) {
    literals.add(match[2])
  }
  return literals
}

function main() {
  const usedTCallKeys = new Set()
  const allStringLiterals = new Set()

  walkDir(SRC_DIR, (filePath) => {
    const content = fs.readFileSync(filePath, 'utf-8')
    for (const k of findTCallKeys(content, filePath)) usedTCallKeys.add(k)
    for (const s of findAllStringLiterals(content)) allStringLiterals.add(s)
  })

  const definedKeys = flattenKeys(JSON.parse(fs.readFileSync(LOCALE_FILE, 'utf-8')))

  const missing = [...usedTCallKeys].filter((k) => !definedKeys.has(k)).sort()

  const unused = [...definedKeys]
    .filter((k) => !DYNAMIC_KEY_PREFIXES.some((prefix) => k.startsWith(prefix)))
    .filter((k) => !allStringLiterals.has(k))
    .sort()

  if (missing.length === 0 && unused.length === 0) {
    console.log('✅ No missing or unused i18n keys.')
    process.exit(0)
  }

  if (missing.length > 0) {
    console.error(`\n❌ Missing keys (used in source, not defined) — ${missing.length}:`)
    missing.forEach((k) => console.error(`  ${k}`))
  }
  if (unused.length > 0) {
    console.error(`\n❌ Unused keys (defined, never referenced) — ${unused.length}:`)
    unused.forEach((k) => console.error(`  ${k}`))
  }
  process.exit(1)
}

main()
