import { describe, it, expect } from 'vitest'
import de from './shared.de.json'
import en from './shared.en.json'

/**
 * Recursively flattens a nested translation object into dot-separated key paths.
 * @param obj - Translation object (or subtree) to flatten.
 * @param prefix - Key path prefix accumulated from parent recursion levels.
 * @returns Set of all leaf key paths, e.g. `errors.donator.not_found`.
 */
function flattenKeys(obj: Record<string, unknown>, prefix = ''): Set<string> {
  const keys = new Set<string>()
  for (const [key, value] of Object.entries(obj)) {
    const path = prefix ? `${prefix}.${key}` : key
    if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
      for (const nested of flattenKeys(value as Record<string, unknown>, path)) {
        keys.add(nested)
      }
    } else {
      keys.add(path)
    }
  }
  return keys
}

describe('locale file parity (AT-144)', () => {
  it('has the exact same set of keys in shared.de.json and shared.en.json', () => {
    const deKeys = flattenKeys(de)
    const enKeys = flattenKeys(en)

    const missingInEn = [...deKeys].filter((key) => !enKeys.has(key)).sort()
    const missingInDe = [...enKeys].filter((key) => !deKeys.has(key)).sort()

    expect(missingInEn, `Keys present in shared.de.json but missing in shared.en.json`).toEqual(
      []
    )
    expect(missingInDe, `Keys present in shared.en.json but missing in shared.de.json`).toEqual(
      []
    )
  })
})
