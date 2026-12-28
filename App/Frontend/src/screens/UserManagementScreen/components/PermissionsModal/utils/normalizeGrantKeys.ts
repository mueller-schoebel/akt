/**
 * Keeps a permission checkbox selection consistent with the backend rule
 * that `write` implies `read` (AT-353).
 */

import { permissionKey } from '@shared/constants'

/**
 * Normalizes a new grant-key selection against the previous one.
 * Ticking `<feature>:write` also ticks `<feature>:read`; unticking
 * `<feature>:read` also unticks `<feature>:write`.
 * @param next - The selection after the user's click.
 * @param previous - The selection before the click.
 * @returns The normalized selection.
 */
export function normalizeGrantKeys(next: string[], previous: string[] = []): string[] {
  const result = new Set(next)
  for (const key of next) {
    if (!previous.includes(key) && key.endsWith(':write')) {
      result.add(permissionKey(key.slice(0, -':write'.length), 'read'))
    }
  }
  for (const key of previous) {
    if (!next.includes(key) && key.endsWith(':read')) {
      result.delete(permissionKey(key.slice(0, -':read'.length), 'write'))
    }
  }
  return [...result]
}
