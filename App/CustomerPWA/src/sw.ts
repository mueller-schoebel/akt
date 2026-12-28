/// <reference lib="webworker" />
/**
 * Custom service worker (HAP-27) — injectManifest strategy.
 *
 * Precaching is handled the same way vite-plugin-pwa's default generateSW
 * strategy would; this file exists only to add the `push`/`notificationclick`
 * listeners generateSW has no hook for.
 */

import { cleanupOutdatedCaches, precacheAndRoute } from 'workbox-precaching'

declare const self: ServiceWorkerGlobalScope

// The generateSW strategy (used before HAP-27) injects these three calls
// automatically for `registerType: 'autoUpdate'`; injectManifest requires
// writing them explicitly, or an updated worker sits in "waiting" until
// every open tab closes instead of activating immediately.
self.skipWaiting()
self.addEventListener('activate', () => self.clients.claim())
cleanupOutdatedCaches()

// Precache only. `/api/**` must never get a runtime cache route: the session
// endpoints answer with Set-Cookie (refresh cookie rotation, #996), and such
// responses must not be cached or replayed.
precacheAndRoute(self.__WB_MANIFEST)

interface PushPayload {
  title: string
  body: string
  url?: string
}

self.addEventListener('push', (event) => {
  if (!event.data) return

  let payload: PushPayload
  try {
    payload = event.data.json() as PushPayload
  } catch {
    return
  }

  event.waitUntil(
    self.registration.showNotification(payload.title, {
      body: payload.body,
      icon: '/kunde/pwa-icon.svg',
      data: { url: payload.url ?? '/kunde/' },
    })
  )
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const url = (event.notification.data as { url?: string } | undefined)?.url ?? '/kunde/'

  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clients) => {
      const existing = clients.find((client) => client.url.includes(url))
      if (existing) return existing.focus()
      return self.clients.openWindow(url)
    })
  )
})

// A browser can silently rotate a push subscription's endpoint/keys (key
// expiry, browser-side cleanup) without any user action. Re-subscribing
// here would need to re-authenticate to the backend, but a service worker
// has no access to the app's in-memory access token, nor to the CSRF cookie
// (no `document.cookie` here, #996) — full silent-renewal handling is deferred; until the user next
// opens the app and usePushSubscription re-checks its subscription, a
// rotated endpoint simply stops receiving pushes rather than erroring.
self.addEventListener('pushsubscriptionchange', () => {
  // Intentionally left as a documented no-op — see comment above.
})
