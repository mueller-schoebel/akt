import { defineConfig, configDefaults } from 'vitest/config'
import react from '@vitejs/plugin-react'
import { loadEnv } from 'vite'
import path from 'path'
import os from 'os'
import { serviceWorkerPlugin, SW_ENTRY } from './vite-plugins/serviceWorker'

// Vitest defaults to one worker per CPU core with no ceiling. On a
// 12-core WSL2 dev box (2026-08-18) this drove system load to 21-53,
// starving the vsock channel WSL uses for all Windows<->Linux
// communication (including VS Code's Remote-WSL connection) until it
// timed out ("WSL ERROR: UtilAcceptVsock:273: accept4 failed 110
// (ETIMEDOUT)") and VS Code's whole server process tree was killed and
// had to reconnect. Confirmed CPU starvation, not memory: oom_kill stayed
// at 0; a kernel "page allocation failure" logged alongside it was a
// symptom of the CPU stall, not the cause. The backend's cross-suite
// lock (AT-189/PR #343) doesn't cover this — it only prevents backend
// and frontend suites from running at the same time, not vitest's own
// unbounded worker count. Cap forks to half the machine's cores (still
// leaves headroom for the IDE/agent processes that were starved before),
// floored at 1 and capped at 4 so a big CI runner doesn't over-parallelize
// either; override with VITEST_MAX_FORKS for a one-off run.
// AT-330: ceiling lowered from 4 to 3 — full runs with 4 jsdom forks were
// repeatedly OOM-killed (exit 137) on the 12-core/~17GB WSL box, while
// `--maxWorkers=3` completed reliably; 3 is now the default, so the CLI
// flag is no longer needed locally or in CI.
// Vitest 4 removed `test.poolOptions`: `poolOptions.forks.maxForks` was
// silently ignored after the upgrade (vitest only logs a DEPRECATED warning),
// so the cap above never applied and vitest used availableParallelism() - 1
// workers instead (11 on a 12-core box, 1 on the 2-vCPU CI runner). The cap is
// now the top-level `test.maxWorkers` below. availableParallelism() also
// honours a CPU affinity mask, unlike os.cpus().
const defaultMaxForks = Math.max(1, Math.min(3, Math.floor(os.availableParallelism() / 2)))
const parsedMaxForks = process.env.VITEST_MAX_FORKS ? Number(process.env.VITEST_MAX_FORKS) : NaN
// A non-numeric override (typo, "auto", ...) must not silently produce NaN
// and defeat the whole point of this cap — fall back to the computed
// default instead of trusting an unvalidated env var.
const maxForks = Number.isFinite(parsedMaxForks) ? Math.max(1, parsedMaxForks) : defaultMaxForks

/**
 * Output name of a Rollup entry: the service worker stays unhashed at /sw.js
 * (its URL must be stable), every other entry keeps the hashed default.
 * @param chunk - The entry chunk.
 * @param chunk.name - Entry name from `rollupOptions.input`.
 * @returns The file name pattern.
 */
const swEntryFileName = (chunk: { name: string }) =>
  chunk.name === 'sw' ? 'sw.js' : 'assets/[name]-[hash].js'

// https://vitejs.dev/config/
const TEST_API_ORIGIN = 'http://localhost:5000'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, __dirname, '')

  // A production build must know its API URL. Without this, a missing value
  // would silently fall back to a localhost address in the shipped bundle.
  if (mode === 'production' && !env.VITE_API_BASE_URL) {
    throw new Error(
      'VITE_API_BASE_URL must be set for production builds (no localhost fallback outside dev).'
    )
  }

  const serverPort = Number(env.VITE_DEV_SERVER_PORT || '5173')
  const serverHost = env.VITE_DEV_SERVER_HOST || '0.0.0.0'
  const allowedHosts = (env.VITE_DEV_ALLOWED_HOSTS || '')
    .split(',')
    .map((host) => host.trim())
    .filter(Boolean)
  const proxyTarget = env.VITE_DEV_PROXY_TARGET || 'http://backend:5000'

  return {
    plugins: [
      react(),
      // Admin service worker (AT-287): production builds only, never in dev/tests.
      serviceWorkerPlugin({
        publicDir: path.resolve(__dirname, 'public'),
        killSwitch: env.VITE_SW_KILL_SWITCH === 'true',
      }),
    ],
    build: {
      rollupOptions: {
        // The service worker is a second entry so it can share the tested
        // routing rules (swStrategy.ts); it is emitted unhashed at /sw.js.
        input: { main: path.resolve(__dirname, 'index.html'), sw: SW_ENTRY },
        output: {
          entryFileNames: swEntryFileName,
        },
      },
    },
    resolve: {
      alias: {
        '@': path.resolve(__dirname, './src'),
        '@shared': path.resolve(__dirname, './src/shared'),
        '@screens': path.resolve(__dirname, './src/screens'),
        // Deprecated aliases (kept for backward compatibility during migration)
        '@components': path.resolve(__dirname, './src/components'),
        '@utils': path.resolve(__dirname, './src/utils'),
        '@types': path.resolve(__dirname, './src/types'),
        '@services': path.resolve(__dirname, './src/services'),
      },
    },
    test: {
      globals: true,
      environment: 'jsdom',
      // The test page must share the API's origin. MSW 3 intercepts at socket level, so
      // jsdom's CORS preflight and origin check now apply to mocked requests
      // (mswjs/msw#2803). Both values are pinned so a local .env cannot split them.
      environmentOptions: { jsdom: { url: TEST_API_ORIGIN } },
      env: { VITE_API_BASE_URL: TEST_API_ORIGIN },
      setupFiles: './src/tests/setup.ts',
      css: true,
      pool: 'forks',
      maxWorkers: maxForks,
      // v8 coverage instrumentation (see coverage block below, now on by
      // default in CI as of AT-188) roughly doubles the cost of tests that
      // do many sequential fireEvent/waitFor cycles (multi-step modal
      // interactions) — measured empirically: two such tests that pass
      // reliably at ~2.5s uninstrumented took >30s and timed out under
      // coverage. 60s keeps headroom for that overhead without masking a
      // real hang (a genuinely stuck test still fails, just later).
      testTimeout: 60000,
      exclude: [...configDefaults.exclude, '**/e2e/**/*', 'scripts/**/*'],
      coverage: {
        provider: 'v8',
        reporter: ['text', 'html', 'json-summary'], // json-summary: AT-304 trend report
        // Anchored to the measured baseline (2026-08-17: statements 64.28%,
        // branches 56.02%, functions 63.39%, lines 65.45%), each with a couple
        // points of headroom so today's suite stays green while still catching
        // a real regression — analogous to the backend's --cov-fail-under=75.
        thresholds: {
          statements: 62,
          branches: 54,
          functions: 60,
          lines: 63,
        },
      },
      onUnhandledError(error) {
        // Known-benign: MSW's node-side XMLHttpRequest interceptor (@mswjs/interceptors)
        // dispatches a request's trailing lifecycle event (e.g. `loadend`) via a plain
        // setTimeout. Under CI load, that timer can fire after the originating test file's
        // jsdom environment has already been torn down between files, at which point the
        // bare global `ProgressEvent` it references is gone — even though src/tests/setup.ts
        // already proactively polyfills it (evidently not reliably enough under load). This
        // always fires strictly after every assertion in the triggering test already passed
        // (test/assertion counts are unaffected), so failing the whole run on it is a false
        // positive, not a real defect. Anything not matching this exact known signature still
        // fails the run normally.
        //
        // `error` here is Vitest's own serialized-across-worker-boundary TestError shape
        // (message/stack/name as plain properties), not a real ReferenceError instance —
        // `instanceof ReferenceError` is always false for it. Check `.name` instead.
        if (
          error.name === 'ReferenceError' &&
          error.message === 'ProgressEvent is not defined' &&
          error.stack?.includes('@mswjs/interceptors')
        ) {
          return false
        }
      },
    },
    server: {
      port: serverPort,
      host: serverHost,
      ...(allowedHosts.length > 0 ? { allowedHosts } : {}),
      proxy: {
        '/api': {
          target: proxyTarget,
          changeOrigin: true,
          secure: false,
        },
      },
    },
    // `vite preview` (used by the E2E suite to serve a real production
    // build instead of paying the dev server's on-demand compile cost per
    // route) reads its own `preview.proxy`, not `server.proxy` — mirror it
    // here so /api still reaches the E2E backend.
    preview: {
      port: serverPort,
      host: serverHost,
      proxy: {
        '/api': {
          target: proxyTarget,
          changeOrigin: true,
          secure: false,
        },
      },
    },
  }
})
