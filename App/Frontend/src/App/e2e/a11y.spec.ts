import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'
import AxeBuilder from '@axe-core/playwright'
import { test, expect, type Page } from '@playwright/test'

/**
 * AT-304 accessibility smoke: runs axe-core (WCAG 2.1 A/AA rules) on the key
 * screens, a form showing its errors and phone width in light and dark mode and writes one JSON report per screen/theme
 * to `App/Frontend/a11y-report/`. The spec itself does not fail on
 * violations: the gate is the `a11y_violations` ratchet
 * (`scripts/ci/ratchet.py --a11y-report`), which counts serious/critical
 * rule violations against `.ratchets/baseline.json`, so existing findings
 * are baselined visibly instead of being allowlisted here. Minor/moderate
 * findings are only reported.
 */

const REPORT_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../a11y-report')
const WCAG_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']
const THEMES = ['light', 'dark'] as const
const PASSWORD = process.env.ADMIN_PASSWORD ?? ''

type Theme = (typeof THEMES)[number]

/** Org admin tabs to scan, by antd tab key (locale independent). */
const ORG_SCREENS = ['home', 'customers', 'items', 'draw', 'dashboard', 'users'] as const

/**
 * Screens also scanned at phone width, where the drawer replaces the tabs.
 * Customers is not among them yet: there the sub-tabs overflow, and Ant Design puts its
 * "more" button inside the tab list (critical `aria-required-children`).
 */
const PHONE_SCREENS = ['home', 'users'] as const
const PHONE_LABELS = { home: 'Home', users: 'Users' } as const

/**
 * Forces the app theme before any page script runs.
 * @param page - Playwright page.
 * @param theme - Theme to force.
 */
async function forceTheme(page: Page, theme: Theme): Promise<void> {
  await page.emulateMedia({ colorScheme: theme })
  await page.addInitScript((mode) => {
    window.localStorage.setItem('theme-mode', mode)
  }, theme)
}

/**
 * Waits until no antd spinner is visible, so axe sees rendered content.
 * @param page - Playwright page.
 */
async function waitForIdle(page: Page): Promise<void> {
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.ant-spin-spinning')).toHaveCount(0, { timeout: 30000 })
  // Dialogs and drawers fade in: axe would measure the contrast of a half visible text.
  await page.waitForFunction(() =>
    document
      .getAnimations()
      .every((a) => a.playState !== 'running' || a.effect?.getTiming().iterations === Infinity)
  )
}

/**
 * Runs axe on the current page and writes the report file.
 * @param page - Playwright page.
 * @param screen - Screen name used in the report.
 * @param theme - Theme the page was rendered in.
 */
async function scan(page: Page, screen: string, theme: Theme): Promise<void> {
  await waitForIdle(page)
  // ThemeContext mirrors the resolved theme on <html data-theme>; guards
  // against silently scanning the light theme twice.
  await expect(page.locator('html')).toHaveAttribute('data-theme', theme)
  const results = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze()
  const violations = results.violations.map((v) => ({
    id: v.id,
    impact: v.impact ?? 'unknown',
    help: v.help,
    helpUrl: v.helpUrl,
    nodes: v.nodes.length,
    targets: v.nodes.slice(0, 5).map((n) => n.target.join(' ')),
  }))
  fs.mkdirSync(REPORT_DIR, { recursive: true })
  fs.writeFileSync(
    path.join(REPORT_DIR, `${screen}-${theme}.json`),
    JSON.stringify({ screen, theme, url: page.url(), violations }, null, 2)
  )
  for (const v of violations) {
    console.log(`[a11y] ${screen}/${theme}: ${v.impact} ${v.id} (${v.nodes} nodes) ${v.helpUrl}`)
  }
}

/**
 * Logs in through the login form.
 * @param page - Playwright page.
 * @param username - Login name.
 * @param orgSlug - Organization slug; empty for the super admin.
 */
async function login(page: Page, username: string, orgSlug: string): Promise<void> {
  await page.goto('/')
  await page.fill('input#login_username', username)
  if (orgSlug) await page.fill('input#login_org_slug', orgSlug)
  await page.fill('input#login_password', PASSWORD)
  await page.click('button[type="submit"]')
}

for (const theme of THEMES) {
  test.describe(`a11y smoke (${theme})`, () => {
    test.beforeEach(async ({ page }) => {
      await forceTheme(page, theme)
    })

    test(`login screen (${theme})`, async ({ page }) => {
      await page.goto('/')
      await expect(page.locator('input#login_username')).toBeVisible()
      await scan(page, 'login', theme)
    })

    test(`org admin screens (${theme})`, async ({ page }) => {
      test.setTimeout(120000)
      await login(page, 'admin', 'default')
      for (const key of ORG_SCREENS) {
        const tab = page.locator(`.ant-tabs-tab[data-node-key="${key}"]`)
        await expect(tab).toBeVisible({ timeout: 30000 })
        await tab.click()
        await expect(tab).toHaveClass(/ant-tabs-tab-active/)
        await scan(page, key, theme)
      }
    })

    test(`form with errors (${theme})`, async ({ page }) => {
      test.setTimeout(60000)
      // The seeded calendar year is drawn and offers no "new" button.
      await page.addInitScript(
        (year) => window.localStorage.setItem('tombola_current_year', year),
        String(new Date().getFullYear() + 1)
      )
      await login(page, 'admin', 'default')
      await page.locator('.ant-tabs-tab[data-node-key="items"]').click()
      await waitForIdle(page)
      await page.getByRole('button', { name: 'New Prize' }).click()
      const dialog = page.getByRole('dialog')
      await dialog.getByRole('button', { name: 'Add block assignment' }).click()
      await dialog.locator('button[type="submit"]').click()
      await expect(dialog.locator('.ant-form-item-explain-error').first()).toBeVisible()
      await scan(page, 'item-form-errors', theme)
    })

    test.describe('phone width', () => {
      test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })

      test(`drawer and screens (${theme})`, async ({ page }) => {
        test.setTimeout(90000)
        await login(page, 'admin', 'default')
        for (const key of PHONE_SCREENS) {
          await page.locator('header .anticon-menu').click()
          const drawer = page.locator('.ant-drawer-content-wrapper')
          await expect(drawer).toBeVisible()
          if (key === PHONE_SCREENS[0]) await scan(page, 'phone-drawer', theme)
          await drawer.getByRole('menuitem', { name: PHONE_LABELS[key] }).click()
          await expect(drawer).toBeHidden()
          await scan(page, `phone-${key}`, theme)
        }
      })
    })

    test(`super admin screen (${theme})`, async ({ page }) => {
      test.setTimeout(60000)
      await login(page, 'superadmin', '')
      await expect(page.locator('input#login_username')).toBeHidden({ timeout: 30000 })
      await scan(page, 'super-admin', theme)
    })
  })
}
