# Context Provider Testing Patterns & Examples

Advanced test patterns for mocking, state changes, and component interactions with React Context.

## Test Examples

### Example 1: Testing useAuth Hook

```typescript
import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { AuthProvider } from '@shared/context'
import { useAuth } from '@shared/hooks'

// Component that uses hook
function TestComponent() {
  const { isAuthenticated, user } = useAuth()
  return <div>{isAuthenticated ? user?.name : 'Not logged in'}</div>
}

describe('useAuth hook', () => {
  it('provides auth context', () => {
    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    expect(screen.getByText(/not logged in/i)).toBeInTheDocument()
  })
})
```

### Example 2: Testing useYear Hook

```typescript
import { YearProvider } from '@shared/context'
import { useYear } from '@shared/hooks'

function YearDisplay() {
  const { selectedYear } = useYear()
  return <div>{selectedYear}</div>
}

describe('useYear hook', () => {
  it('provides year context', () => {
    render(
      <YearProvider>
        <YearDisplay />
      </YearProvider>
    )

    expect(screen.getByText(/202\d/)).toBeInTheDocument()
  })
})
```

### Example 3: Component Interaction with Context

```typescript
import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AuthProvider } from '@shared/context'
import { LoginForm } from './LoginForm'

describe('LoginForm with Auth Context', () => {
  it('calls login handler on submit', async () => {
    const handleSuccess = vi.fn()
    const user = userEvent.setup()

    render(
      <AuthProvider>
        <LoginForm onSuccess={handleSuccess} onCancel={() => {}} />
      </AuthProvider>
    )

    await user.type(screen.getByLabelText(/email/i), 'test@example.com')
    await user.type(screen.getByLabelText(/password/i), 'password123')
    await user.click(screen.getByRole('button', { name: /login/i }))

    expect(handleSuccess).toHaveBeenCalled()
  })
})
```

## Mocking Context Hooks

### Pattern: Mock Authentication State

When you need to mock authentication state without using actual provider:

```typescript
import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ProtectedComponent } from './ProtectedComponent'

// Mock the entire hook
vi.mock('@shared/hooks', () => ({
  useAuth: () => ({
    isAuthenticated: true,
    user: { id: 1, name: 'Test User' },
    login: vi.fn(),
    logout: vi.fn(),
  }),
}))

describe('Protected Component', () => {
  it('renders for authenticated user', () => {
    render(<ProtectedComponent />)
    expect(screen.getByText(/welcome test user/i)).toBeInTheDocument()
  })
})
```

### Pattern: Mock Multiple Hooks

```typescript
vi.mock('@shared/hooks', () => ({
  useAuth: () => ({
    isAuthenticated: true,
    user: { id: 1, name: 'Admin' },
  }),
  useYear: () => ({
    selectedYear: 2025,
    setYear: vi.fn(),
  }),
}))
```

## Testing Context State Changes

### Pattern: State Updates After User Action

```typescript
import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { AuthProvider } from '@shared/context'
import { LoginForm } from './LoginForm'

describe('Auth State Changes', () => {
  it('updates authenticated state after login', async () => {
    const user = userEvent.setup()

    const { rerender } = render(
      <AuthProvider>
        <LoginForm onSuccess={() => {}} onCancel={() => {}} />
      </AuthProvider>
    )

    // Perform login
    await user.type(screen.getByLabelText(/email/i), 'test@example.com')
    await user.type(screen.getByLabelText(/password/i), 'password123')
    await user.click(screen.getByRole('button', { name: /login/i }))

    // Verify state changed
    // Rerender to reflect state update
    rerender(
      <AuthProvider>
        <LoginForm onSuccess={() => {}} onCancel={() => {}} />
      </AuthProvider>
    )

    // Assert authenticated
    expect(screen.queryByText(/not logged in/i)).not.toBeInTheDocument()
  })
})
```

## Related Documentation

- [Context Provider Testing Basics](./context-provider-testing.md)
- [Context Provider/Hook Mismatch (Debugging)](../../../documentation/common-pitfalls/frontend-api/context-provider-mismatch.md)
- [Testing Best Practices](../fundamentals/testing-best-practices.md)
- [Frontend Architecture](../../../documentation/architecture/frontend/architecture.md)
