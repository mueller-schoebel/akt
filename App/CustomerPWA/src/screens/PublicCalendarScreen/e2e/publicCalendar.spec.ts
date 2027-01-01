import { test, expect } from '@playwright/test'

// `app_e2e_pwa.py` seeds the "default" org's calendar-clock override to
// December 10 of the current year (see that file's docstring) — days 1-10
// are open, 11-24 are locked, regardless of the real date the suite runs on.
const ORG_SLUG = 'default'
const OPEN_DAY = 5
const LOCKED_DAY = 20

test.describe('Public Advent calendar (unauthenticated)', () => {
  test.beforeEach(({ page }) => {
    page.on('pageerror', (err) => {
      console.error(`BROWSER ERROR: ${err.message}`)
    })
  })

  test('shows the 24-door grid for a known organization', async ({ page }) => {
    await page.goto(`/kunde/${ORG_SLUG}`)

    await expect(page.getByRole('heading', { name: 'Adventskalender' })).toBeVisible()

    for (let day = 1; day <= 24; day++) {
      await expect(page.getByTestId(`door-${day}`)).toBeVisible()
    }
  })

  test('an open door reveals its prize/sponsor info', async ({ page }) => {
    await page.goto(`/kunde/${ORG_SLUG}`)

    const openDoor = page.getByTestId(`door-${OPEN_DAY}`)
    await expect(openDoor).toBeEnabled()
    await openDoor.click()

    const dialog = page.getByRole('dialog', { name: `Türchen ${OPEN_DAY}` })
    await expect(dialog).toBeVisible()
    // Either a drawn prize (sponsor + winning number) or the explicit
    // "nothing drawn yet" placeholder — never nothing at all, and never the
    // locked door's total absence of detail content.
    await expect(dialog.getByText(/Gewinnnummer: \d+|Noch nichts ausgelost/).first()).toBeVisible()
  })

  test('a locked (future) door does not reveal a prize', async ({ page }) => {
    await page.goto(`/kunde/${ORG_SLUG}`)

    const lockedDoor = page.getByTestId(`door-${LOCKED_DAY}`)
    await expect(lockedDoor).toBeDisabled()

    // A disabled button can't be clicked via a real user gesture — assert
    // no dialog is (or becomes) visible, confirming the UI never exposes a
    // locked day's prize state.
    await expect(page.getByRole('dialog', { name: `Türchen ${LOCKED_DAY}` })).toHaveCount(0)
  })
})
