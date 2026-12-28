import { EVENT_CATALOG, PAGE_PATHS, PROPERTY_VALUES } from './analyticsCatalog'
import type { EventName, PagePath, PropertyName } from './analyticsCatalog'

const MAX_VALUE_LENGTH = 64
const ERROR_CODE_PATTERN = /^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$/

/**
 * Reports why a property value must not be sent, or `null` if it passes.
 * Generic guards run first so that a mistake in the closed sets still cannot leak PII.
 * @param key - Property name (already known to be allowed for the event).
 * @param value - Candidate value.
 * @returns Human-readable rejection reason, or `null` when acceptable.
 */
function rejectionReason(key: PropertyName, value: unknown): string | null {
  if (typeof value === 'number') return 'raw numbers are not allowed, use a bucket'
  if (typeof value !== 'string' && typeof value !== 'boolean') return 'unsupported value type'
  if (typeof value === 'string') {
    if (value.length > MAX_VALUE_LENGTH) return 'value too long'
    if (value.includes('@')) return 'value looks like an e-mail address'
  }
  if (key === 'error_code') {
    return typeof value === 'string' && ERROR_CODE_PATTERN.test(value)
      ? null
      : 'not a dot-namespaced error_code'
  }
  const allowed: readonly (string | boolean)[] = PROPERTY_VALUES[key]
  return allowed.includes(value) ? null : 'value not in the allowed set'
}

/**
 * Filters event properties against the allowlist for that event.
 * Unknown keys and invalid values are dropped; the event itself is still sent without them.
 * Never throws; warns in development builds so mistakes surface while coding.
 * @param name - Event name (must be in the catalog, otherwise nothing is sent).
 * @param props - Properties supplied by the caller (untrusted at runtime).
 * @returns Sanitized properties, or `null` if the event name is not in the catalog.
 */
export function sanitizeEventProps(
  name: string,
  props: Record<string, unknown> | undefined
): Record<string, string | boolean> | null {
  if (!Object.hasOwn(EVENT_CATALOG, name)) {
    warn(`unknown event "${name}" dropped`)
    return null
  }
  const allowedKeys: readonly string[] = EVENT_CATALOG[name as EventName]
  const clean: Record<string, string | boolean> = {}
  for (const [key, value] of Object.entries(props ?? {})) {
    const reason = allowedKeys.includes(key)
      ? rejectionReason(key as PropertyName, value)
      : 'property not allowed for this event'
    if (reason) warn(`property "${key}" of "${name}" dropped: ${reason}`)
    else clean[key] = value as string | boolean
  }
  return clean
}

/**
 * Normalizes a pageview path to a known route pattern (query string and hash stripped).
 * @param path - Candidate path.
 * @returns The allowed path, or `null` (with a dev warning) when it is not a known pattern.
 */
export function sanitizePagePath(path: string): PagePath | null {
  const bare = path.split(/[?#]/)[0]
  if ((PAGE_PATHS as readonly string[]).includes(bare)) return bare as PagePath
  warn('pageview dropped: path is not a known route pattern')
  return null
}

/**
 * Development-only warning channel (silent in production builds).
 * @param message - What was dropped and why; must not contain the rejected value itself.
 */
function warn(message: string): void {
  if (import.meta.env.DEV) console.warn(`[analytics] ${message}`)
}
