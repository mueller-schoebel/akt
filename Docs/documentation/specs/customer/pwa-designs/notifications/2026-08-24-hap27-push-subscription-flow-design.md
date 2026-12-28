# HAP-27: Push subscription flow (service worker, permission, storage) — design

## Scope decision: Account Mode only

The ticket says "keyed to the watched/owned winning number", but Guest
Mode (HAP-21) is pure `localStorage` with no server identity at all — there
is nothing to key a server-side subscription against without inventing a
new unauthenticated identity scheme the ticket doesn't ask for. The
CustomerPWA design spec's own Account-vs-Guest comparison already lists
push alerts as an Account Mode capability. Push subscriptions are
therefore captured only for authenticated `CustomerAccount`s; Guest Mode
gets no push support in this ticket.

## Subscription granularity: per account, not per winning number

A browser's Web Push subscription (one `endpoint` + key pair) belongs to
one browser/device instance, not to a specific ticket. Storing one
`PushSubscription` row per `WinningNumber` would mean re-subscribing
separately for every ticket a customer registers, even though it's the
same browser endpoint each time. Instead, `PushSubscription` is keyed to
`customer_account_id` (default/shared bind, alongside `customer_account`)
— HAP-28's send step resolves "who to notify for today's winners" by
joining `CustomerAccount` → `Customer.portal_account_id` → `WinningNumber`
in each org at send time, not by filtering subscriptions themselves.

## VAPID keys generated now, unused until HAP-28

`VAPID_PUBLIC_KEY`/`VAPID_PRIVATE_KEY` config and a `generate_vapid_keypair()`
helper (`app/core/shared/utils/vapid.py`) are added now because the public
key must stay stable for the lifetime of every subscription — rotating it
later invalidates every existing browser subscription. The private key
sits unused in config until HAP-28 wires up `pywebpush` (or similar) to
actually send payloads; adding that dependency now, with nothing calling
it, would just be dead weight.

## Service worker: switched to `injectManifest`

`vite-plugin-pwa`'s default `generateSW` strategy only emits a
precache-only Workbox worker with no hook for custom event listeners.
Switched to `injectManifest` (`src/sw.ts`, precaching still handled via
`precacheAndRoute(self.__WB_MANIFEST)`) so `push`/`notificationclick`
listeners could be added. `sw.ts` needs its own `tsconfig.sw.json`
(`lib: ["WebWorker"]`) since the app's own `tsconfig.app.json` uses the
DOM lib, and the two conflict on globals like `self`.

## Deferred (documented, not blocking)

- **`pushsubscriptionchange` handling is a documented no-op.** A browser
  can silently rotate a subscription's endpoint/keys without user action;
  re-subscribing from inside the service worker would need to
  re-authenticate to the backend, but a service worker has no access to
  the app's `localStorage`-held JWT (separate storage context from the
  page). Until the user next opens the app and re-checks their
  subscription, a silently rotated endpoint just stops receiving pushes
  rather than erroring — acceptable for now, but a real gap if silent
  rotation turns out to be common in practice.
- No UI to review/manage push subscriptions after enabling (no "disable"
  button surfaced yet, though `usePushNotifications.disable()` exists).
- `usePushNotifications` never calls `pushManager.getSubscription()` on
  mount, so a returning user with `permission === 'granted'` but a deleted
  server-side row (e.g. an admin purge) has no path back to re-subscribing
  — the banner stays hidden since it only shows for `permission ===
  'default'`. Worth a follow-up ticket to reconcile browser vs. server
  subscription state on load.
- iOS Safari's PWA push support has real constraints (requires "Add to
  Home Screen" first, iOS 16.4+) — not specifically handled or messaged in
  this ticket; `isPushSupported()` will correctly report `'unsupported'`
  on unsupported iOS versions, so the banner just won't show, but there's
  no explicit "install to home screen first" guidance for iOS users.
