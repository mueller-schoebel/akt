import { test, expect, type Page } from '@playwright/test'

/**
 * App/Backend/app_e2e.py seeds the E2E org for the current calendar year and
 * ends with a completed draw for it. Since #965 a year with a draw rejects new
 * winning numbers, so the happy path pins the following year, which the seed
 * never touches.
 */
const SEEDED_DRAW_YEAR = new Date().getFullYear()
const DRAW_FREE_YEAR = SEEDED_DRAW_YEAR + 1
const YEAR_STORAGE_KEY = 'tombola_current_year'

/**
 * Pins the year the app starts with (YearContext reads it from localStorage)
 * before any page script runs.
 * @param page - The Playwright page.
 * @param year - The year to select.
 */
async function pinYear(page: Page, year: number) {
  await page.addInitScript(
    ([key, value]) => window.localStorage.setItem(key, value),
    [YEAR_STORAGE_KEY, String(year)] as const,
  )
}

/**
 * Logs in as the seeded admin and waits for the Home tab.
 * @param page - The Playwright page.
 */
async function login(page: Page) {
  await page.goto('/')
  await page.fill('input#login_username', 'admin')
  await page.fill('input#login_org_slug', 'default')
  await page.fill('input#login_password', process.env.ADMIN_PASSWORD ?? '')
  await page.click('button[type="submit"]')
  await expect(page.getByRole('tab', { name: /Home/i })).toBeVisible()
}

/**
 * Asserts the header's year selector shows `year`, so the pinned year is
 * checked rather than assumed.
 * @param page - The Playwright page.
 * @param year - The expected year.
 */
async function expectSelectedYear(page: Page, year: number) {
  const yearSelect = page
    .locator('.ant-select')
    .filter({ has: page.getByRole('combobox', { name: /Year|Jahr/i }) })
  await expect(yearSelect).toContainText(String(year))
}

/**
 * Creates a customer with a per-attempt unique name (so a retry never trips over
 * a row left behind by a failed attempt), filters the list to it and returns
 * its table row.
 * @param page - The Playwright page.
 * @param lastName - Unique last name.
 * @returns The customer's table row locator.
 */
async function createCustomer(page: Page, lastName: string) {
  const customersTab = page.getByRole('tab', { name: /Customers|Kunden/i })
  await expect(customersTab).toBeVisible()
  await customersTab.click()

  const newCustomerButton = page.getByRole('button', { name: /New Customer|Neuer Kunde/i })
  await expect(newCustomerButton).toBeVisible()
  await newCustomerButton.click()

  await page.fill('input#first_name', 'Jane')
  await page.fill('input#last_name', lastName)
  await page.fill('input#email', `jane.${lastName.toLowerCase()}@example.com`)

  const saveButton = page.getByRole('button', { name: /Save|Speichern|Erstellen|Create/i })
  await expect(saveButton).toBeVisible()
  await saveButton.click()
  // While the save runs the dialog keeps the keyboard focus: Enter would hit its close
  // button instead of the search box.
  await expect(page.locator('input#first_name')).toBeHidden()

  // The seeded year has many customers sorted by name, so the new one may sit
  // on a later page: narrow the list to it via the search box.
  const searchInput = page.getByPlaceholder(/Search by name|Suche nach Name/i)
  await searchInput.fill(lastName)
  await searchInput.press('Enter')

  const customerRow = page.locator(`tr:has-text("Jane ${lastName}")`)
  await expect(customerRow).toBeVisible()
  return customerRow
}

/**
 * Opens the inline "+" input in a customer row and submits a number.
 * @param row - The customer's table row.
 * @param number - The winning number to add.
 */
async function addInlineNumber(row: ReturnType<Page['locator']>, number: string) {
  const addButton = row.getByRole('button', { name: /Add winning number|Gewinnzahl hinzufügen/ })
  await expect(addButton).toBeVisible()
  await addButton.click()

  const numberInput = row.getByRole('textbox', { name: /New winning number|Neue Gewinnzahl/ })
  await expect(numberInput).toBeVisible()
  await numberInput.fill(number)
  await numberInput.press('Enter')
}

test.describe('Customer and Winning Numbers E2E Flow', () => {
  test.beforeEach(async ({ page }) => {
    // Log console errors to console
    page.on('console', (msg) => {
      if (msg.type() === 'error') console.log(`BROWSER CONSOLE [error]: ${msg.text()}`)
    })
    page.on('pageerror', (err) => {
      console.error(`BROWSER ERROR: ${err.message}`)
    })
  })

  test('should create a customer and add a winning number', async ({ page }) => {
    await pinYear(page, DRAW_FREE_YEAR)
    await login(page)
    await expectSelectedYear(page, DRAW_FREE_YEAR)

    const customerRow = await createCustomer(page, `Doe${Date.now()}`)
    await addInlineNumber(customerRow, '420')

    // Verify the gold winning number tag "420" is now visible in the row
    await expect(customerRow.locator('span.ant-tag:has-text("420")')).toBeVisible()
  })

  test('should reject adding a winning number in a year that already has a draw', async ({
    page,
  }) => {
    await pinYear(page, SEEDED_DRAW_YEAR)
    await login(page)
    await expectSelectedYear(page, SEEDED_DRAW_YEAR)

    const customerRow = await createCustomer(page, `Locked${Date.now()}`)
    await addInlineNumber(customerRow, '421')

    // The backend's error_code is translated (translateApiError), not its raw message.
    await expect(
      page.getByText(
        /A draw has already been run for this year\. Winning numbers can no longer be added\.|Für dieses Jahr wurde bereits/,
      ),
    ).toBeVisible()
    await expect(customerRow.locator('span.ant-tag:has-text("421")')).toHaveCount(0)
  })

  test('saves a double click once and moves the keyboard into the delete question (issue 265)', async ({
    page,
  }) => {
    await pinYear(page, DRAW_FREE_YEAR)
    await login(page)
    const lastName = `Twice${Date.now()}`
    let posts = 0
    // Held back, so that the second click lands while the first save is still running.
    await page.route(/\/api\/customers(\?.*)?$/, async (route) => {
      if (route.request().method() === 'POST') {
        posts += 1
        await new Promise((resolve) => setTimeout(resolve, 1000))
      }
      await route.continue()
    })

    await page.getByRole('tab', { name: /Customers|Kunden/i }).click()
    await page.getByRole('button', { name: /New Customer|Neuer Kunde/i }).click()
    await page.fill('input#first_name', 'Jane')
    await page.fill('input#last_name', lastName)
    await page.getByRole('button', { name: /Save|Speichern|Erstellen|Create/i }).dblclick()
    await expect(page.locator('input#first_name')).toBeHidden()
    const search = page.getByPlaceholder(/Search by name|Suche nach Name/i)
    await search.fill(lastName)
    await search.press('Enter')
    const row = page.locator(`tr:has-text("Jane ${lastName}")`)
    await expect(row).toHaveCount(1)
    expect(posts).toBe(1)

    const deleteButton = row.getByRole('button', { name: /Delete|Löschen/i })
    await deleteButton.focus()
    await page.keyboard.press('Enter')
    const no = page.getByRole('button', { name: /^(No|Nein)$/ })
    await expect(no).toBeFocused()
    await page.keyboard.press('Escape')
    await expect(no).toBeHidden()
    await expect(deleteButton).toBeFocused()
  })
})
