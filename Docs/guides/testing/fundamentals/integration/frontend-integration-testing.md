# Frontend Integration Testing Guide

Test how multiple React components and services work together.

## What is a Frontend Integration Test?

Tests multiple frontend elements together (e.g., hooks, context providers, components, api requests) to verify complete feature flows.

- Slower than unit tests (~100-300ms)
- Verifies state flow and visual updates
- Mocks API boundaries using Vitest/MSW

## Test Structure

Integration tests are co-located directly within their functional domain (features, services, or contexts):

```bash
src/shared/services/customer/
├── customerService.ts
└── customerService.test.ts
```

## Running Tests

Run all unit/integration tests using:

```bash
cd App/Frontend
npm run test:run                                 # Single run of all tests
```

## Example: Complete Flow

```typescript
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { vi } from 'vitest'
import * as apiService from '@/services/apiService'

vi.mock('@/services/apiService')

describe('Auth Flow', () => {
  test('register then login', async () => {
    vi.mocked(apiService.register).mockResolvedValue({ id: 1 })
    vi.mocked(apiService.login).mockResolvedValue({ access_token: 'test' })

    const user = userEvent.setup()
    render(<App />)

    // Navigate to registration
    await user.click(screen.getByText(/register/i))

    // Fill and submit
    await user.type(screen.getByLabelText(/username/i), 'testuser')
    await user.type(screen.getByLabelText(/email/i), 'test@example.com')
    await user.type(screen.getByLabelText(/password/i), 'Pass123!')
    await user.click(screen.getByRole('button', { name: /register/i }))

    // Should redirect to login
    await waitFor(() => {
      expect(screen.getByLabelText(/username/i)).toHaveValue('testuser')
    })
  })
})
```

## Test Fixtures

Common frontend wrapper helper for provider contexts:

```typescript
const renderWithProviders = (component) =>
  render(<AuthProvider><AppProvider>{component}</AppProvider></AuthProvider>)
```

## Related Documentation

- [Testing Philosophy](../../../../documentation/strategy/testing/testing-philosophy.md) — Why we test
- [Unit Testing](../unit-testing.md) — Individual components
- [Backend Integration Testing](backend-integration-testing.md) — API integration tests
- [Testing Best Practices](../testing-best-practices.md) — Patterns & conventions
