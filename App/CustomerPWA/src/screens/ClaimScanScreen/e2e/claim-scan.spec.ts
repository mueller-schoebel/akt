import { test, expect } from '@playwright/test'

// HAP-48: the in-app scan screen hands a ticket code off to ClaimScreen's
// auto-claim deep link. The camera path is covered by unit tests (a fake
// camera feed with a rendered QR code is too flaky across CI browsers);
// this spec drives the same hand-off through manual entry of an export URL.
//
// It deliberately uses a well-formed but never-seeded secret: the only
// seeded (number, secret) pair in `app_e2e_pwa.py` is consumed by
// `ClaimScreen/e2e/claim.spec.ts`, and a server-validated "not found" still
// proves the number and secret reached the claim endpoint from the scan.
const ORG_SLUG = 'default'
const UNKNOWN_SECRET = 'e2e00000-0000-0000-0000-000000000098'

test.describe('Ticket scan hand-off', () => {
  test('entering a printed ticket URL in-app claims it without retyping anything', async ({ page }) => {
    await page.goto(`/kunde/${ORG_SLUG}/claim`)

    await page.getByRole('link', { name: /Jetzt erstellen/i }).click()
    const uniqueEmail = `e2e-scan-${Date.now()}-${Math.floor(Math.random() * 10000)}@example.com`
    await page.getByLabel('E-Mail-Adresse').fill(uniqueEmail)
    await page.getByLabel('Passwort').fill('SecurePass123!')
    await page.getByRole('button', { name: 'Konto erstellen' }).click()

    // Register redirects back to the scan screen it was reached from.
    await expect(page.getByRole('heading', { name: 'Los scannen' })).toBeVisible()

    await page
      .getByLabel('Dein Code')
      .fill(`https://tombola.example.org/kunde/${ORG_SLUG}/claim/${UNKNOWN_SECRET}?number=1`)
    await page.getByRole('button', { name: 'Weiter' }).click()

    await expect(page).toHaveURL(new RegExp(`/kunde/${ORG_SLUG}/claim/${UNKNOWN_SECRET}\\?number=1$`))
    await expect(page.getByRole('alert')).toHaveText('Dieser Code wurde nicht gefunden.')
  })
})
