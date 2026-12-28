import { test, expect } from '@playwright/test'

test.describe('Authentication E2E Flow', () => {
  test.beforeEach(({ page }) => {
    // Log console messages to help debug client-side crashes
    page.on('console', (msg) => {
      console.log(`BROWSER CONSOLE [${msg.type()}]: ${msg.text()}`)
    })
    page.on('pageerror', (err) => {
      console.error(`BROWSER ERROR: ${err.message}`)
    })
  })

  test('should redirect to login if unauthenticated', async ({ page }) => {
    // Navigate to the root URL
    await page.goto('/')

    // Should be redirected to the login page (username and password inputs should be visible)
    await expect(page.locator('input#login_username')).toBeVisible()
    await expect(page.locator('input#login_password')).toBeVisible()
  })

  test('should show error on invalid credentials', async ({ page }) => {
    await page.goto('/')

    // Fill in invalid credentials
    await page.fill('input#login_username', 'wronguser')
    await page.fill('input#login_password', 'wrongpass')

    // Submit form
    await page.click('button[type="submit"]')

    // An error alert should appear
    await expect(page.getByRole('alert')).toBeVisible()
  })

  test('should log in successfully with admin credentials and log out', async ({ page }) => {
    await page.goto('/')

    // Fill in seeded admin credentials
    await page.fill('input#login_username', 'admin')
    await page.fill('input#login_org_slug', 'default')
    await page.fill('input#login_password', process.env.ADMIN_PASSWORD ?? '')

    // Submit form
    await page.click('button[type="submit"]')

    // No welcome modal since AT-213 removed it — wait for the app shell instead.
    await expect(page.getByRole('tab', { name: /Home/i })).toBeVisible()

    // Logout lives in the header hamburger menu; choosing it opens a confirm modal
    await page.getByRole('button', { name: /Menu|Menü/i }).click()
    const logoutButton = page.getByRole('menuitem', { name: /Logout|Abmelden/i })
    await expect(logoutButton).toBeVisible()
    await logoutButton.click()

    // Confirm the logout in the modal (supports both English "Yes" and German "Ja")
    const confirmButton = page.getByRole('button', { name: /Yes|Ja/i })
    await expect(confirmButton).toBeVisible()
    await confirmButton.click()

    // Should be redirected back to the login screen
    await expect(page.locator('input#login_username')).toBeVisible()
  })
})
