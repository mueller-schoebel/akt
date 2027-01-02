import { test, expect, type Page } from '@playwright/test'

// `app_e2e_pwa.py` seeds one unclaimed WinningNumber with this exact
// (number, claim_secret) pair for the "default" org — see that file's
// docstring. It sits above the realistic 1-100 demo pool, so it can never
// collide with a customer-owned ticket, and within the year's highest
// ticket number (200).
const ORG_SLUG = 'default'
const VALID_SECRET = 'e2e00000-0000-0000-0000-000000000001'
const VALID_NUMBER = '199'
// Well-formed UUID (passes the backend's format check) that was never
// seeded, so the claim resolves to "not found" rather than "invalid format".
const UNKNOWN_SECRET = 'e2e00000-0000-0000-0000-000000000099'

/**
 * Registers a fresh, unique account starting from the claim page, then
 * returns once registration has redirected back to it. A new email per
 * call keeps the test independent of whatever accounts already exist
 * (locally, `reuseExistingServer` means the same seeded DB survives
 * across repeated runs).
 * @param page - The Playwright page to drive.
 * @param secret - The claim_secret path segment to start the flow from.
 */
async function registerFromClaimPage(page: Page, secret: string) {
  await page.goto(`/kunde/${ORG_SLUG}/claim/${secret}`)

  await expect(
    page.getByText('Bitte melde dich an oder erstelle ein Konto, um deine Gewinnnummer zu registrieren.')
  ).toBeVisible()

  await page.getByRole('link', { name: /Jetzt erstellen/i }).click()
  await expect(page.getByRole('heading', { name: 'Konto erstellen' })).toBeVisible()

  const uniqueEmail = `e2e-claim-${Date.now()}-${Math.floor(Math.random() * 10000)}@example.com`
  await page.getByLabel('E-Mail-Adresse').fill(uniqueEmail)
  await page.getByLabel('Passwort').fill('SecurePass123!')
  await page.getByRole('button', { name: 'Konto erstellen' }).click()

  // Register redirects back to the claim page it was reached from.
  await expect(page.getByRole('heading', { name: 'Gewinnnummer registrieren' })).toBeVisible()
}

test.describe('Winning-number claim flow', () => {
  test('registering a winning number with a valid claim_secret succeeds', async ({ page }) => {
    await registerFromClaimPage(page, VALID_SECRET)

    await page.getByLabel('Deine Gewinnnummer').fill(VALID_NUMBER)
    await page.getByRole('button', { name: 'Registrieren' }).click()

    await expect(page.getByText(`Gewinnnummer ${VALID_NUMBER} erfolgreich registriert!`)).toBeVisible()
  })

  test('registering with an invalid claim_secret fails with a visible, server-validated error', async ({
    page,
  }) => {
    await registerFromClaimPage(page, UNKNOWN_SECRET)

    await page.getByLabel('Deine Gewinnnummer').fill('1')
    await page.getByRole('button', { name: 'Registrieren' }).click()

    const alert = page.getByRole('alert')
    await expect(alert).toBeVisible()
    await expect(alert).toHaveText('Dieser Code wurde nicht gefunden.')
  })
})
