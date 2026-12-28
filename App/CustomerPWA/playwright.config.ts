import { defineConfig, devices } from '@playwright/test'
import { randomBytes } from 'crypto'
import fs from 'fs'
import os from 'os'
import path from 'path'
import { fileURLToPath } from 'url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

// Throwaway admin password for this run (no credential in source). It is set before
// the webServer env below is read and inherited by the worker processes, so the
// seeded admin and the login in the specs agree. Export ADMIN_PASSWORD yourself to
// reuse an already running e2e backend. The prefix satisfies the password policy.
process.env.ADMIN_PASSWORD ??= `Aa1!${randomBytes(12).toString('hex')}`

const isWin = os.platform() === 'win32'
// Use the backend virtualenv's Python when present (local dev). CI installs
// dependencies directly into the runner's Python without creating a venv, so
// fall back to that — mirrors App/Frontend/playwright.config.ts.
const venvPython = isWin ? 'venv\\Scripts\\python.exe' : 'venv/bin/python'
const venvPythonAbsolute = path.resolve(__dirname, '../Backend', venvPython)
const pythonPath = fs.existsSync(venvPythonAbsolute) ? venvPython : isWin ? 'python' : 'python3'

/**
 * Playwright E2E testing configuration for the Customer PWA.
 *
 * Mirrors App/Frontend/playwright.config.ts's shape (own webServer-managed
 * backend + frontend, hermetic per run) but points at `app_e2e_pwa.py`
 * (this package's own seed data — a pinned demo calendar-clock date and a
 * known claim_secret, see that file's docstring) and its own dev port,
 * distinct from Frontend's 5179 so both suites' dev servers can coexist.
 */
export default defineConfig({
  testDir: './src',
  testMatch: '**/*.spec.ts',
  /* Run tests in files sequentially to prevent database state collisions */
  fullyParallel: false,
  workers: 1,
  /* Fail the build on CI if you accidentally left test.only in the source code. */
  forbidOnly: !!process.env.CI,
  /* Retry on CI only */
  retries: process.env.CI ? 2 : 0,
  /* Reporter to use. */
  reporter: 'list',
  /* CI runners have shown enough shared-resource contention to blow the
   * 5s default on ordinary, correct assertions (confirmed by re-running
   * the exact same failures locally, reliably, well under 5s) — a
   * different test each run, not one specific slow flow. Give CI more
   * room across the board rather than special-case timeouts test by test. */
  expect: { timeout: process.env.CI ? 20000 : 5000 },
  /* Shared settings for all the projects below. */
  use: {
    /* Base URL to use in actions like `await page.goto('/')`. */
    baseURL: 'http://127.0.0.1:5180',
    /* Collect trace when retrying the failed test. */
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },

  /* Configure projects for major browsers */
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],

  /* Run local dev servers before starting the tests */
  webServer: [
    {
      command: `cd ../Backend && ${pythonPath} app_e2e_pwa.py`,
      url: 'http://127.0.0.1:5000/health',
      reuseExistingServer: !process.env.CI,
      stdout: 'pipe',
      stderr: 'pipe',
      // app_e2e_pwa.py calls the same scripts.seed.seed_admin as
      // app_e2e.py and refuses to run without ADMIN_PASSWORD set (AT-62:
      // no credential hardcoded in source) — mirrors Frontend's
      // playwright.config.ts, which already has this.
      env: { ADMIN_PASSWORD: process.env.ADMIN_PASSWORD },
    },
    {
      // CI serves a real production build via `vite preview` instead of
      // the dev server: `vite dev` compiles each route's module graph
      // on-demand on first request, which under contended CI runners has
      // been observed to leave a page mid-render well past even a
      // generous expect timeout. A prebuilt bundle serves every route at
      // the same (fast) speed from the first request. Local dev keeps
      // `vite dev` for hot reload.
      command: process.env.CI
        ? 'npm run build && npm run preview -- --port 5180 --strictPort'
        : 'npm run dev -- --port 5180 --strictPort',
      url: 'http://127.0.0.1:5180/',
      reuseExistingServer: !process.env.CI,
      stdout: 'pipe',
      stderr: 'pipe',
      // Both the dev server and `vite preview` proxy /api to this target
      // (vite.config.ts's `server.proxy`/`preview.proxy`); the package
      // default (`http://backend:5000`, a docker-compose service name)
      // doesn't resolve outside a container, so point it at the
      // locally-run app_e2e_pwa.py above instead.
      env: { VITE_DEV_PROXY_TARGET: 'http://127.0.0.1:5000' },
    },
  ],
})
