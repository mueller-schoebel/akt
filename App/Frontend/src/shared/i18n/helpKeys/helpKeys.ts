/**
 * Static extraction of help-text keys (AT-296) so a missing `help.<screen>.<element>` translation
 * fails the test suite instead of rendering a raw key in the UI.
 */

/** Required shape of every help key: `help.<screen>.<element>` (camelCase segments). */
export const HELP_KEY_PATTERN = /^help\.[a-z][A-Za-z0-9]*\.[a-z][A-Za-z0-9]*$/

const HELP_KEY_USAGE = /\bhelpKey\s*(?:=|:)\s*\{?\s*(['"`])((?:(?!\1).)+)\1/g

/**
 * Finds literal help keys passed as `helpKey="…"`, `helpKey={'…'}` or `helpKey: '…'`.
 * Comments are ignored. Dynamic (non-literal) keys are invisible here by design; keep help keys
 * literal.
 * @param source - Source text of one file.
 * @returns The literal help keys used in the file.
 */
export function extractHelpKeys(source: string): string[] {
  const code = source.replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '')
  return [...code.matchAll(HELP_KEY_USAGE)].map((match) => match[2])
}

/**
 * Flattens a nested translation object into dot-separated leaf keys.
 * @param obj - Translation object (or subtree).
 * @param prefix - Key path accumulated from parent levels.
 * @returns All leaf key paths.
 */
export function flattenLocaleKeys(obj: Record<string, unknown>, prefix = ''): Set<string> {
  const keys = new Set<string>()
  for (const [key, value] of Object.entries(obj)) {
    const path = prefix ? `${prefix}.${key}` : key
    if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
      flattenLocaleKeys(value as Record<string, unknown>, path).forEach((nested) =>
        keys.add(nested)
      )
    } else {
      keys.add(path)
    }
  }
  return keys
}

/**
 * Reports help keys that are malformed or missing from a locale.
 * @param used - Help keys referenced in source.
 * @param locale - Flattened keys of one locale file.
 * @returns Problems, one human-readable line each (empty when all is well).
 */
export function findHelpKeyProblems(used: Iterable<string>, locale: Set<string>): string[] {
  const problems: string[] = []
  for (const key of new Set(used)) {
    if (!HELP_KEY_PATTERN.test(key)) problems.push(`${key}: does not match help.<screen>.<element>`)
    else if (!locale.has(key)) problems.push(`${key}: missing translation`)
  }
  return problems.sort()
}
