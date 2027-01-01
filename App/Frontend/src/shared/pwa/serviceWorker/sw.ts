/**
 * Admin service worker (AT-287). Built as `/sw.js` by `vite-plugins/serviceWorker.ts`
 * (production builds only); the plugin replaces the two placeholders below with
 * the precache list and the build version.
 *
 * - Precaches only the content-hashed app shell (+ offline page, icons).
 * - Never intercepts `/api/*`, auth, analytics or non-GET requests.
 * - Navigations: network-first, offline page when the network fails. HTML is never cached,
 *   so nothing tenant-specific ends up in a cache (logout/org switch need no purge).
 * - Updates: a new worker waits until the page sends `SKIP_WAITING` (user clicked "reload").
 */
import { CACHE_PREFIX, OFFLINE_URL, strategyFor } from './swStrategy'

/** Minimal service-worker typings (the app tsconfig uses the DOM lib, not WebWorker). */
interface SwExtendableEvent extends Event {
  waitUntil(promise: Promise<unknown>): void
}
interface SwFetchEvent extends SwExtendableEvent {
  request: Request
  respondWith(response: Promise<Response>): void
}
interface SwMessageEvent extends SwExtendableEvent {
  data: unknown
  origin: string
}
interface SwGlobal {
  location: Location
  skipWaiting(): Promise<void>
  clients: { claim(): Promise<void> }
  addEventListener(type: 'install' | 'activate', listener: (event: SwExtendableEvent) => void): void
  addEventListener(type: 'fetch', listener: (event: SwFetchEvent) => void): void
  addEventListener(type: 'message', listener: (event: SwMessageEvent) => void): void
}

const sw = self as unknown as SwGlobal & {
  __PRECACHE_MANIFEST__: string[]
  __SW_VERSION__: string
}
const PRECACHE: string[] = sw.__PRECACHE_MANIFEST__
const CACHE_NAME = CACHE_PREFIX + sw.__SW_VERSION__
const PRECACHED = new Set(PRECACHE)

sw.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE.map((url) => new Request(url, { cache: 'reload' }))))
  )
})

sw.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME)
            .map((key) => caches.delete(key))
        )
      )
      .then(() => sw.clients.claim())
  )
})

sw.addEventListener('message', (event) => {
  if (event.origin !== sw.location.origin) return
  if ((event.data as { type?: string } | null)?.type === 'SKIP_WAITING') void sw.skipWaiting()
})

sw.addEventListener('fetch', (event) => {
  const { request } = event
  const strategy = strategyFor(request, sw.location.origin, PRECACHED)
  if (strategy === 'navigation') {
    event.respondWith(
      fetch(request).catch(() =>
        caches.match(OFFLINE_URL, { cacheName: CACHE_NAME }).then((r) => r ?? Response.error())
      )
    )
  } else if (strategy === 'cache-first') {
    event.respondWith(
      caches.match(request, { cacheName: CACHE_NAME }).then((r) => r ?? fetch(request))
    )
  }
  // 'network': no respondWith -> the browser handles it, nothing is cached.
})
