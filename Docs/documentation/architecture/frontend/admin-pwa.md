# Admin PWA: manifest, icons, install prompt, service worker

Scope: the **admin frontend** (`App/Frontend`) as an installable app (Epic AT-283, stories AT-286 and AT-287).
The Customer PWA (`App/CustomerPWA`, scope `pwa`) is a separate app and not covered here.
Commit scope for this work: `admin-pwa`.

## What exists

| Piece            | Where                                                                                                                                           |
| ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Web app manifest | `App/Frontend/public/manifest.webmanifest` (linked from `index.html`)                                                                           |
| Icons            | `public/icon-{192,512}.png` (purpose `any`), `public/icon-maskable-{192,512}.png`, `apple-touch-icon.png` (180 px), `favicon.ico`/`favicon.svg` |
| Icon generator   | `App/Frontend/scripts/generate-pwa-icons.py` (Python + Pillow, outputs committed)                                                               |
| iOS meta tags    | `index.html` (`apple-mobile-web-app-*`, `mobile-web-app-capable`)                                                                               |
| `theme-color`    | Created before paint by `public/theme-init.js`, kept in sync by `ThemeProvider` (`applyResolvedTheme`)                                          |
| Install UI       | `InstallPrompt` (`src/shared/components/InstallPrompt`) in the shared `AppHeader`, driven by `useInstallPrompt`                                 |
| Serving          | `nginx.conf`: `application/manifest+json`, `Cache-Control: no-cache`, CSP `manifest-src 'self'` (in `nginx/security-headers.conf`)                                                 |
| Tests            | `src/shared/pwa/manifest/manifest.test.ts`, `useInstallPrompt.test.tsx`, `InstallPrompt.test.tsx`, `themeInit.test.ts`                          |

## Colours

The manifest is static JSON, so it holds literal hex values (the `lint:colors` guard only scans `src/`).
`manifest.test.ts` asserts they equal the light-palette tokens, so they cannot drift:

- `theme_color` = `colors.primary` = `#223A52` (header colour)
- `background_color` = `colors.background` = `#FBFAF7`
- Accent dot in the icons: `#5FD8CC` (`colors.accent`)

A manifest cannot change per mode. The per-mode value lives in the `theme-color` meta:
`#223A52` (light) or `#1B2F44` (dark, `darkColors.primary`). It is deliberately **not** a static
`<meta media="(prefers-color-scheme: dark)">`: those would win over the user's explicit light/dark choice.
`theme-init.js` duplicates the two hex values (it is a plain script, CSP `script-src 'self'`);
`themeInit.test.ts` checks them against the palettes.

## Icons

Run `python3 scripts/generate-pwa-icons.py` from `App/Frontend` (needs `pip install pillow`) and commit the PNGs.
The M/S glyphs are **our own geometric drawing** (same paths as `favicon.svg`), not the CI logo; the Vault
CI source is not in the repo. Replace the paths in the script once the official asset is available.

- `any`: rounded tile with transparent corners.
- `maskable`: full-bleed square, glyph inside the central 80 % circle (safe zone).
- `apple-touch-icon`: opaque full-bleed 180 px (iOS rounds the corners itself).

## Install prompt UX

- Chromium (Android/Desktop): `beforeinstallprompt` is captured, the mini-infobar is suppressed, and a
  download icon appears in the header next to the theme toggle; it opens the native dialog.
- iOS Safari (no prompt API): the same icon opens a modal explaining "Teilen" then "Zum Home-Bildschirm".
- Hidden when already installed (`display-mode: standalone`, `navigator.standalone`, `appinstalled`) and in
  other iOS browsers. No banner and no dismissal persistence: the button is passive.

## Installability and Lighthouse

Chrome currently needs only a valid manifest (name, icons 192/512, `start_url`, `display`) served over HTTPS.
A service worker is not required for that; it was added separately in AT-287 (below).
AT-197 (Lighthouse CI) is not blocked by this.

## Manual checklist (needs real devices, HTTPS)

- [ ] Android Chrome: header icon visible, tap shows the install dialog, app opens standalone with the mint-on-navy icon (not clipped).
- [ ] Android: after install the icon disappears from the header; the status bar follows light/dark.
- [ ] iOS Safari: header icon opens the hint; "Zum Home-Bildschirm" yields the opaque icon; launched app has no icon in the header.
- [ ] Desktop Chrome/Edge: install icon in the address bar and the header icon both work.
- [ ] Switch theme light/dark: `theme-color` changes (check via DevTools Elements).

## Service worker (AT-287)

Hand-written, no Workbox runtime: the routing rules fit in one tested module and stay readable.

| Piece          | Where                                                                                     |
| -------------- | ----------------------------------------------------------------------------------------- |
| Worker source  | `src/shared/pwa/serviceWorker/sw.ts`, rules in `swStrategy.ts` (unit-tested)              |
| Build          | `vite-plugins/serviceWorker.ts`: second Rollup entry emitted as unhashed `dist/sw.js`     |
| Registration   | `useServiceWorkerUpdate` (production builds only), mounted via `UpdatePrompt` in `App`    |
| Offline page   | `public/offline.html` (static, de/en, no script)                                          |
| Serving        | `nginx.conf`: `/sw.js` with `Cache-Control: no-cache`; CSP `worker-src 'self'` (in `nginx/security-headers.conf`)            |
| Tests          | `swStrategy.test.ts`, `serviceWorkerPlugin.test.ts`, `useServiceWorkerUpdate.test.tsx`, `UpdatePrompt.test.tsx`, `manifest.test.ts` |

### Strategy per request

| Request                                                      | Strategy                                         |
| ------------------------------------------------------------ | ------------------------------------------------ |
| `/api/*` (incl. `/api/auth/*`), `/analytics/*`, `/health`    | not intercepted (network only, never cached)     |
| any non-GET, any cross-origin request                        | not intercepted                                  |
| page navigation                                              | network-first, `offline.html` on network failure; HTML is never cached |
| precached hashed asset (`/assets/*`, offline page, icons)    | cache-first                                      |
| anything else                                                | not intercepted                                  |

Only build assets are cached, never API responses or HTML, so no data of one organisation can be served
to another: logout and org switch need no cache purge. Offline editing is out of scope (AT-288).

### Versioning and updates

- The plugin injects the precache list and a version (hash of the list plus `offline.html`) into `sw.js`.
  Any changed asset changes its hashed file name, hence the worker's bytes, so the browser installs a new worker.
- Caches are named `admin-shell-<version>`; `activate` deletes older `admin-shell-*` caches.
- A new worker **waits**. The app shows a small notice "Neue Version verfügbar – Neu laden". Only the click
  sends `SKIP_WAITING` (the worker accepts messages from its own origin only); the page reloads on
  `controllerchange`. A running draw is never interrupted;
  closing the notice keeps the old version until all tabs are closed.
- Open tabs check for a new `sw.js` hourly; nginx serves it with `no-cache`.
- Disabled in `vite dev` and vitest (`import.meta.env.PROD`); E2E uses `serviceWorkers: 'block'`.

### Kill switch

If a broken worker ships: set `VITE_SW_KILL_SWITCH=true` in `App/Frontend/.env` on the host and recreate the
frontend container (no rebuild, #72). At start the container serves the shipped `sw-kill.js` as `sw.js`,
which deletes all `admin-shell-*` caches, unregisters itself and reloads open tabs, and the app stops
registering. The next deploy rewrites `Frontend/.env`, so add the variable to the deploy workflow as well. Browsers pick it up on the next navigation (at the latest after 24 h, the browser's update cap).
Keep the switch on for at least one release cycle, then remove the variable to re-enable the worker.

### Manual checklist (Chrome DevTools, production build over HTTPS or `vite preview`)

- [ ] Application > Service workers: `/sw.js` activated; Cache storage holds only `admin-shell-*` with `/assets/*`, icons, `offline.html`.
- [ ] Network: `/api/*` requests show no "(ServiceWorker)" source; nothing from `/api` in Cache storage.
- [ ] Offline (DevTools "Offline"), reload: offline page appears; back online, reload: app works.
- [ ] Deploy a new build, keep the tab open: notice appears, the draw screen keeps working; "Neu laden" switches to the new version.
- [ ] Kill switch on: worker disappears from DevTools, caches are empty, app still works.

## Remaining

- AT-288: offline behaviour beyond the fallback page, see the [concept](../../specs/platform/admin-offline/2027-01-02-admin-offline-design.md) (proposal, not built).
- Optionally the official CI logo for the icons; optional `screenshots` in the manifest for the richer install UI.
