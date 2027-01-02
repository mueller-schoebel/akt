import { test, expect, type Page } from '@playwright/test'

/**
 * On phones every header control must lie inside the screen: the menu button is
 * the only way to navigation, year selection, profile and logout. jsdom has no
 * layout, so this runs in a real browser.
 */

const PASSWORD = process.env.ADMIN_PASSWORD ?? ''
const WIDTHS = [320, 360, 390, 430, 520, 576]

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
  await expect(page.locator('header')).toBeVisible({ timeout: 30000 })
}

/**
 * Offers installation like Chromium does, so the header carries its widest set of controls.
 * @param page - Playwright page.
 */
async function offerInstall(page: Page): Promise<void> {
  await page.evaluate(() => window.dispatchEvent(new Event('beforeinstallprompt')))
  await expect(page.locator('header .anticon-download')).toBeVisible()
}

/**
 * Asserts that all header buttons and the page itself fit the configured width.
 * The width is the one set for the test: a mobile layout viewport grows with overflow.
 * @param page - Playwright page.
 * @param width - Screen width.
 */
async function expectHeaderInside(page: Page, width: number): Promise<void> {
  const buttons = page.locator('header button')
  await expect(buttons.first()).toBeVisible()
  for (const button of await buttons.all()) {
    const box = await button.boundingBox()
    expect(box).not.toBeNull()
    expect(box!.x).toBeGreaterThanOrEqual(0)
    expect(box!.x + box!.width).toBeLessThanOrEqual(width)
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
}

for (const width of WIDTHS) {
  test.describe(`phone header at ${width} px`, () => {
    test.use({ viewport: { width, height: 844 }, isMobile: true, hasTouch: true, locale: 'de-DE' })

    test('keeps the menu button and the add button on screen', async ({ page }) => {
      await login(page, 'admin', 'default')
      await offerInstall(page)
      await expectHeaderInside(page, width)

      await page.locator('header .anticon-menu').click()
      await page.getByRole('menuitem', { name: 'Kunden' }).click()
      const add = page.locator('.ant-float-btn')
      await expect(add).toBeVisible({ timeout: 30000 })
      const box = await add.boundingBox()
      expect(box!.x + box!.width).toBeLessThanOrEqual(width)
    })

    test('keeps the super admin menu button on screen', async ({ page }) => {
      await login(page, 'superadmin', '')
      await offerInstall(page)
      await expectHeaderInside(page, width)
    })
  })
}
