/**
 * Pure routing rules of the admin service worker (AT-287). Kept free of
 * service-worker globals so the rules can be unit-tested in jsdom.
 */

/** Prefix of every cache the admin service worker owns. */
export const CACHE_PREFIX = 'admin-shell-'

/** Offline fallback page (precached, served for failed navigations). */
export const OFFLINE_URL = '/offline.html'

/**
 * Paths that must always go straight to the network and are never cached:
 * the API (including auth with its HttpOnly refresh cookie and CSRF header),
 * the same-origin analytics proxy and the health check.
 */
export const NETWORK_ONLY_PREFIXES = ['/api/', '/analytics/', '/health'] as const

/**
 * How the service worker handles a request:
 * - `network`: not intercepted at all (browser default, nothing cached),
 * - `navigation`: network-first, offline page on network failure (HTML itself is never cached),
 * - `cache-first`: precached, content-hashed app-shell asset.
 */
export type SwStrategy = 'network' | 'navigation' | 'cache-first'

/** The request properties the strategy depends on. */
export interface SwRequestInfo {
  /** Absolute request URL. */
  url: string
  /** HTTP method. */
  method: string
  /** `Request.mode` (`navigate` for page loads). */
  mode: string
}

/**
 * Picks the caching strategy for a request.
 * @param request - Method, mode and URL of the request.
 * @param origin - The service worker's own origin.
 * @param precached - Set of precached same-origin paths (e.g. `/assets/index-abc.js`).
 * @returns The strategy to apply.
 */
export function strategyFor(
  request: SwRequestInfo,
  origin: string,
  precached: ReadonlySet<string>
): SwStrategy {
  if (request.method !== 'GET') return 'network'
  const url = new URL(request.url)
  if (url.origin !== origin) return 'network'
  const isNetworkOnly = NETWORK_ONLY_PREFIXES.some(
    (prefix) => url.pathname === prefix.replace(/\/$/, '') || url.pathname.startsWith(prefix)
  )
  if (isNetworkOnly) return 'network'
  if (request.mode === 'navigate') return 'navigation'
  if (precached.has(url.pathname)) return 'cache-first'
  return 'network'
}

/**
 * Builds the precache list from the emitted build files: content-hashed
 * assets under `assets/` plus the given static extras. HTML entry points and
 * the service worker itself are excluded, as are source maps.
 * @param bundleFiles - File names emitted by the build (relative, no leading slash).
 * @param extras - Additional absolute paths to precache (offline page, icons).
 * @returns Sorted, de-duplicated list of absolute paths.
 */
export function buildPrecacheList(
  bundleFiles: readonly string[],
  extras: readonly string[]
): string[] {
  const hashed = bundleFiles
    .filter((file) => file.startsWith('assets/') && !file.endsWith('.map'))
    .map((file) => `/${file}`)
  return [...new Set([...hashed, ...extras])].sort()
}
