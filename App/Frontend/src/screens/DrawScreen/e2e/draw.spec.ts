import { test, expect } from '@playwright/test'

test.describe('Draw E2E Flow', () => {
  test.beforeEach(async ({ page }) => {
    // Log console errors to console
    page.on('console', (msg) => {
      if (msg.type() === 'error') console.log(`BROWSER CONSOLE [error]: ${msg.text()}`)
    })
    page.on('pageerror', (err) => {
      console.error(`BROWSER ERROR: ${err.message}`)
    })

    // Login as admin (no welcome modal since AT-213 removed it)
    await page.goto('/')
    await page.fill('input#login_username', 'admin')
    await page.fill('input#login_org_slug', 'default')
    await page.fill('input#login_password', process.env.ADMIN_PASSWORD ?? '')
    await page.click('button[type="submit"]')
    await expect(page.getByRole('tab', { name: /Home/i })).toBeVisible()
  })

  test('should execute draw and display results', async ({ page }) => {
    // This test's page load fires a burst of ~10 concurrent requests
    // (login, demo/status, exports/types, years/metadata, draws/latest) —
    // reproduces reliably fast locally, but under contended CI runners has
    // been observed to leave the execute button disabled for the whole
    // default 30s test budget. Give it more room rather than accept
    // occasional false failures on an otherwise-correct flow.
    test.setTimeout(60000)

    // Navigate to the Draw tab
    const drawTab = page.getByRole('tab', { name: /Draw|Ziehung/i })
    await expect(drawTab).toBeVisible()
    await drawTab.click()

    // Trigger the draw by clicking the execute button
    // It says "Auslosung starten" / "Start Draw" (first time) or "Auslosung durchführen" / "Execute Draw" (re-execute)
    const executeButton = page.getByRole('button', {
      name: /Execute Draw|Perform Draw|Auslosung durchführen|Start Draw|Auslosung starten/i,
    })
    await expect(executeButton).toBeVisible()
    // AT-136: the button starts disabled until useYearMetadataStatus's async
    // check resolves (year metadata exists in the seeded E2E data, but the
    // check is still a network round-trip) — wait for it to actually become
    // clickable, not just rendered, or the click can land on a disabled
    // button and time out.
    await expect(executeButton).toBeEnabled({ timeout: 30000 })
    await executeButton.click()

    // Executing opens a confirmation modal: the AT-155 "start the draw now?" dialog
    // for a first draw, or the overwrite/force dialog if a draw already exists. Match
    // either modal's confirm button (both locales) and wait briefly, since it only
    // renders after the click / initial round-trip completes.
    const confirmButton = page.getByRole('button', {
      name: /Confirm|Bestätigen|Ja, jetzt auslosen|Yes, start the draw/i,
    })
    try {
      await confirmButton.waitFor({ state: 'visible', timeout: 3000 })
      await confirmButton.click()
    } catch {
      // No existing draw for this year - it executed directly, nothing to confirm.
    }

    // Verify statistics cards are rendered. The card title carries a HelpTooltip whose
    // help text sits in the same element after the label, so match the label at the
    // start of the title instead of the whole text.
    const statTitle = page
      .locator('.ant-statistic-title')
      .filter({ hasText: /^(Distinct Prizes|Verschiedene Preise)\b/ })
      .first()
    await expect(statTitle).toBeVisible()

    // Verify the results list / table is visible
    const tableHeader = page
      .locator('th:has-text("Winning Number"), th:has-text("Gewinnzahl")')
      .first()
    await expect(tableHeader).toBeVisible()

    // Verify some draw assignments rows are rendered (the table should have rows)
    const row = page.locator('.ant-table-row').first()
    await expect(row).toBeVisible()
  })
})
