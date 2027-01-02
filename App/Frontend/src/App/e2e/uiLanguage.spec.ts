import { test, expect } from '@playwright/test'

/** A browser reporting a regional German code gets a German page throughout. */

const PASSWORD = process.env.ADMIN_PASSWORD ?? ''

test.use({ locale: 'de-DE' })

test('declares German and shows German component texts for de-DE', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator('html')).toHaveAttribute('lang', 'de')

  await page.fill('input#login_username', 'admin')
  await page.fill('input#login_org_slug', 'default')
  await page.fill('input#login_password', PASSWORD)
  await page.click('button[type="submit"]')
  await page.getByRole('tab', { name: 'Benutzer' }).click()
  await page.getByRole('button', { name: /Neuer Benutzer/ }).click()
  await expect(page.getByRole('dialog').getByRole('button', { name: 'Abbrechen' })).toBeVisible()
  await page.keyboard.press('Escape')

  await page.locator('header .anticon-menu').click()
  await page.getByRole('menuitem', { name: 'Sprache' }).hover()
  await page.getByRole('menuitem', { name: 'English' }).click()
  await expect(page.locator('html')).toHaveAttribute('lang', 'en')
})
