import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import type { Plugin } from 'vite'
import { buildPrecacheList, OFFLINE_URL } from '../src/shared/pwa/serviceWorker/swStrategy'

/** Source of the service worker, bundled as an extra Rollup entry. */
export const SW_ENTRY = resolve(__dirname, '../src/shared/pwa/serviceWorker/sw.ts')

/** Static (non-hashed) public files the shell needs offline. */
const STATIC_EXTRAS = [OFFLINE_URL, '/favicon.svg', '/icon-192.png', '/icon-512.png']

/**
 * Kill switch (AT-287): a worker that removes every admin cache, unregisters
 * itself and reloads open tabs so they run without a service worker.
 */
export const KILL_SWITCH_SW = `self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith('admin-shell-')).map((k) => caches.delete(k))))
      .then(() => self.registration.unregister())
      .then(() => self.clients.matchAll({ type: 'window' }))
      .then((clients) => clients.forEach((c) => c.navigate(c.url)))
  );
});
`

/**
 * Emits `/sw.js` in production builds: injects the precache list and a
 * version derived from it (hashed file names + offline page content), so
 * every deploy that changes the shell produces a byte-different worker.
 * Also emits `/sw-kill.js` for the runtime kill switch (nginx/40-runtime-config.sh).
 * With `killSwitch` the regular worker is replaced by {@link KILL_SWITCH_SW}.
 * @param options - `publicDir` for the offline page, `killSwitch` flag.
 * @param options.publicDir - Absolute path of the Vite public directory.
 * @param options.killSwitch - Emit the self-unregistering worker instead.
 * @returns The Vite plugin (build only).
 */
export function serviceWorkerPlugin(options: { publicDir: string; killSwitch: boolean }): Plugin {
  return {
    name: 'admin-service-worker',
    apply: 'build',
    generateBundle(_outputOptions, bundle) {
      const swChunk = bundle['sw.js']
      if (!swChunk || swChunk.type !== 'chunk') {
        this.error('sw.js chunk missing from the bundle')
      }
      if (swChunk.imports.length > 0) {
        this.error(`sw.js must be self-contained, but imports ${swChunk.imports.join(', ')}`)
      }
      // Always shipped: the container swaps it in for /sw.js without a rebuild (#72).
      this.emitFile({ type: 'asset', fileName: 'sw-kill.js', source: KILL_SWITCH_SW })
      if (options.killSwitch) {
        swChunk.code = KILL_SWITCH_SW
        return
      }
      const precache = buildPrecacheList(
        Object.keys(bundle).filter((file) => file !== 'sw.js'),
        STATIC_EXTRAS
      )
      const offline = readFileSync(resolve(options.publicDir, OFFLINE_URL.slice(1)), 'utf8')
      const version = createHash('sha256')
        .update(JSON.stringify(precache))
        .update(offline)
        .digest('hex')
        .slice(0, 12)
      const header =
        `self.__PRECACHE_MANIFEST__=${JSON.stringify(precache)};` +
        `self.__SW_VERSION__=${JSON.stringify(version)};\n`
      swChunk.code = header + swChunk.code
    },
  }
}
