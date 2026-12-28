# End-to-End (E2E) Testing Guide

Test complete user journeys in a real browser environment.

## What is E2E Testing?

Tests the **entire application** from a user's perspective in a real browser. Slow (seconds per test) but catches real browser behavior and UI issues.

**Tool:** AdventskalenderTombola uses **Playwright** (multi-browser, mobile support, network mocking, parallel).

## Setup

```bash
cd App/Frontend
npm install --save-dev @playwright/test
npx playwright install chromium
```

**Config (App/Frontend/playwright.config.ts):**

```typescript
import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false, // Run sequentially to avoid DB state conflicts
  workers: 1,
  use: {
    baseURL: 'http://localhost:5173',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: 'cd ../Backend && venv/bin/python app_e2e.py',
      port: 5000,
      reuseExistingServer: !process.env.CI,
    },
    {
      command: 'npm run dev',
      port: 5173,
      reuseExistingServer: !process.env.CI,
    },
  ],
})
```

## Test Structure

```bash
e2e/
├── auth.spec.ts
├── customer.spec.ts
└── workflows/complete-draw.spec.ts
```

## Running Tests

From the **workspace root directory**:

```bash
make test-e2e                                # Run all Playwright E2E tests
npm run test:e2e                             # Alternative root script
```

From the **App/Frontend directory**:

```bash
npx playwright test                          # Run all E2E tests
npx playwright test e2e/auth.spec.ts        # Run specific E2E file
npx playwright test --ui                    # Open Playwright UI Inspector
npx playwright test --headed                # Run in headed mode
```

## Implemented E2E Tests

The actual test cases are located in the `App/Frontend/e2e/` folder. They cover the most critical user journeys:

1. **Authentication Flow** ([auth.spec.ts](../../../../App/Frontend/src/screens/AuthScreen/e2e/auth.spec.ts))
   - Verifies redirecting unauthenticated users to `/login`.
   - Validates error messages on wrong logins.
   - Tests successful admin login, welcome modal dismissal, and logout.

2. **Customer Management** ([customer.spec.ts](../../../../App/Frontend/src/screens/CustomerManagementScreen/e2e/customer.spec.ts))
   - Navigates to the Customers tab, creates a new customer.
   - Adds a winning number inline to the customer row and verifies the tag display.

3. **Tombola Drawing** ([draw.spec.ts](../../../../App/Frontend/src/screens/DrawScreen/e2e/draw.spec.ts))
   - Navigates to the Draw tab.
   - Runs a draw for the current year (using seeded test data), resolves confirmation overrides, and validates that stats and results tables are rendered.

4. **Accessibility smoke** ([a11y.spec.ts](../../../../App/Frontend/src/App/e2e/a11y.spec.ts), AT-304)
   - Runs axe-core (`@axe-core/playwright`, WCAG 2.1 A/AA) on login, home, customers, items, draw, dashboard and the Super Admin screen, each in light and dark mode (`app_e2e.py` seeds a `superadmin` for this).
   - Writes one JSON report per screen/theme to `App/Frontend/a11y-report/`; the gate is the `a11y_violations` ratchet, see [Ratchets](../../../documentation/ops/devops/github-actions/ratchets/ratchets.md).

## Advanced Patterns

**Network mocking:**

```typescript
await page.route('**/api/**', (route) => route.abort('failed'))
```

**File upload:**

```typescript
await page.locator('input[type="file"]').setInputFiles('data.csv')
```

**Multiple tabs:**

```typescript
const page2 = await context.newPage()
// Shared cookies/session with page1
```

## Best Practices

- Use semantic locators: `button:has-text()`, `input[aria-label]`
- Wait explicitly: `expect().toBeVisible()` not `waitForTimeout()`
- Test behavior, not implementation
- Isolate tests (each starts fresh)
- Mock external APIs
- Test happy path + error cases

## Debugging

```bash
npx playwright test --debug              # Step through test
npx playwright test --headed --video=on  # Record video
```

Track files with `trace: 'on'` in config — opens trace viewer with network/DOM/console data.

## CI/CD Integration

E2E tests are automatically run on GitHub Actions for every pull request or push to `main` via the `e2e-tests` job in `.github/workflows/tests.yml`:

```yaml
e2e-tests:
  name: Playwright E2E Tests
  runs-on: ubuntu-latest
  needs: [frontend-tests, backend-tests, security-checks]
  steps:
    - uses: actions/checkout@v6
    - name: Setup Node & Python ...
    - name: Install dependencies
      run: |
        cd App/Backend && pip install -r requirements.txt
        cd ../Frontend && npm ci
        npx playwright install --with-deps chromium
    - name: Run Playwright E2E Tests
      run: make test-e2e
    - name: Upload Playwright Report
      uses: actions/upload-artifact@v4
      if: always()
      with:
        name: playwright-report
        path: App/Frontend/playwright-report/
```

## Related Documentation

- [Testing Philosophy](../../../documentation/strategy/testing/testing-philosophy.md) — Why we test
- [Unit Testing](unit-testing.md) — Individual functions
- [Backend Integration Testing](./integration/backend-integration-testing.md) — API integration tests
- [Frontend Integration Testing](./integration/frontend-integration-testing.md) — UI component integration tests
- [Testing Best Practices](testing-best-practices.md) — Patterns & conventions
