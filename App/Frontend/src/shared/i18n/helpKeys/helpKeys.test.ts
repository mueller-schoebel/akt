import { describe, it, expect } from 'vitest'
import de from '../locales/shared.de.json'
import en from '../locales/shared.en.json'
import { extractHelpKeys, findHelpKeyProblems, flattenLocaleKeys } from './helpKeys'

const sources = import.meta.glob(['/src/**/*.{ts,tsx}', '!/src/**/*.test.{ts,tsx}'], {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>

describe('extractHelpKeys', () => {
  it('finds attribute, expression and object-property usages', () => {
    const src = `
      <HelpTooltip helpKey="help.a.b" />
      <HelpTooltip helpKey={'help.c.d'}>x</HelpTooltip>
      const cfg = { helpKey: "help.e.f" }
    `
    expect(extractHelpKeys(src)).toEqual(['help.a.b', 'help.c.d', 'help.e.f'])
  })

  it('ignores dynamic values and unrelated strings', () => {
    expect(extractHelpKeys('<HelpTooltip helpKey={key} /> tr("help.a.b")')).toEqual([])
  })
})

describe('findHelpKeyProblems', () => {
  const locale = new Set(['help.a.b'])

  it('reports a missing translation', () => {
    expect(findHelpKeyProblems(['help.a.b', 'help.a.missing'], locale)).toEqual([
      'help.a.missing: missing translation',
    ])
  })

  it('reports keys that break the help.<screen>.<element> convention', () => {
    expect(findHelpKeyProblems(['users.edit', 'help.only'], locale)).toHaveLength(2)
  })

  it('accepts a clean set', () => {
    expect(findHelpKeyProblems(['help.a.b', 'help.a.b'], locale)).toEqual([])
  })
})

describe('help keys used in source (AT-296)', () => {
  const used = Object.values(sources).flatMap(extractHelpKeys)

  it('scans real source files', () => {
    expect(used).toContain('help.entityList.edit')
  })

  it.each([
    ['shared.de.json', de],
    ['shared.en.json', en],
  ])('every helpKey in source is a well-formed key present in %s', (_name, locale) => {
    expect(findHelpKeyProblems(used, flattenLocaleKeys(locale))).toEqual([])
  })
})
