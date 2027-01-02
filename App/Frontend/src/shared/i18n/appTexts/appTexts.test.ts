import fs from 'node:fs'
import path from 'node:path'
import ts from 'typescript'
import { describe, expect, it } from 'vitest'
import deApp from 'virtual:locales/de/app'
import i18n from '../i18n'
import de from '../locales/shared.de.json'
import en from '../locales/shared.en.json'

const SRC = path.resolve(__dirname, '../../..')
const APP_TEXTS = path.join(SRC, 'shared/i18n/appTexts/appTexts.ts')

/** Keys that login-page modules mention but only use after sign-in, with the shell loaded. */
const USED_AFTER_SIGN_IN = [
  'draw.donator_no_common_day',
  'draw.results.donators_unknown',
  'draw.already_exists',
  'draw.year_metadata_missing',
  'items.form.save_error',
  'year_metadata.not_found',
]

/**
 * Resolves an import of a source module to its file.
 * @param from - Importing file.
 * @param specifier - The import specifier.
 * @returns The imported file, or `null` for a package.
 */
function resolveImport(from: string, specifier: string): string | null {
  const alias = /^@(shared|screens|components|utils|types|services)(?=\/|$)/
  let base: string
  if (specifier.startsWith('.')) base = path.resolve(path.dirname(from), specifier)
  else if (specifier.startsWith('@/')) base = path.join(SRC, specifier.slice(2))
  else if (alias.test(specifier))
    base = path.join(
      SRC,
      specifier.replace(alias, (_, dir) => dir)
    )
  else return null
  const candidates = ['', '.ts', '.tsx', '/index.ts', '/index.tsx'].map((end) => base + end)
  return candidates.find((file) => fs.existsSync(file) && fs.statSync(file).isFile()) ?? null
}

/**
 * Collects the files the bundler puts into the same download as `entry`: everything reached
 * by static imports, without `import type` and `import()`.
 * @param entry - Start file.
 * @returns The files, including `entry`.
 */
function staticImports(entry: string): Set<string> {
  const files = new Set([entry])
  for (const file of files) {
    if (!/\.tsx?$/.test(file)) continue
    const source = ts.createSourceFile(file, fs.readFileSync(file, 'utf8'), ts.ScriptTarget.Latest)
    for (const node of source.statements) {
      if (!ts.isImportDeclaration(node) && !ts.isExportDeclaration(node)) continue
      const typeOnly = ts.isImportDeclaration(node)
        ? node.importClause?.isTypeOnly
        : node.isTypeOnly
      if (typeOnly || !node.moduleSpecifier) continue
      const target = resolveImport(file, (node.moduleSpecifier as ts.StringLiteral).text)
      if (target) files.add(target)
    }
  }
  return files
}

const loginFiles = staticImports(path.join(SRC, 'main.tsx'))

describe('locale texts of the login page (#64)', () => {
  it('together with the login texts holds the whole locale file', () => {
    expect(i18n.getResourceBundle('de', 'shared')).toEqual(de)
    expect(i18n.getResourceBundle('en', 'shared')).toEqual(en)
  })

  it('keeps the rest of the texts out of the login download', () => {
    expect(loginFiles).not.toContain(APP_TEXTS)
    const shell = path.join(SRC, 'App/AuthenticatedShell/AuthenticatedShell.tsx')
    expect(staticImports(shell)).toContain(APP_TEXTS)
  })

  it('has every text the login page refers to', () => {
    const keyPattern = new RegExp(
      `['"\`](?:shared:)?((?:${Object.keys(deApp).join('|')})\\.[a-z0-9_.]+)['"\`]`,
      'g'
    )
    const missing = [...loginFiles]
      .filter((file) => /\.tsx?$/.test(file))
      .flatMap((file) => [...fs.readFileSync(file, 'utf8').matchAll(keyPattern)])
      .map((match) => match[1])
      .filter((key) => !USED_AFTER_SIGN_IN.includes(key))

    expect(missing, 'Add the section to LOGIN_SECTIONS in vite-plugins/localeParts.ts').toEqual([])
  })
})
