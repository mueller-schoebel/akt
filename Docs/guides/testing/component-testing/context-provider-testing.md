# Testing React Context Providers

**Goal**: Write tests for components that depend on React Context hooks without runtime provider errors.

## Provider Wrapping Pattern

### Basic Pattern: Wrap Component in Provider

When testing a component that uses `useAuth()`, wrap it with `AuthProvider`:

```typescript
import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { AuthProvider } from '@shared/context'
import { LoginForm } from './LoginForm'

describe('LoginForm', () => {
  it('renders login form', () => {
    render(
      <AuthProvider>
        <LoginForm onSuccess={() => {}} onCancel={() => {}} />
      </AuthProvider>
    )

    expect(screen.getByRole('button', { name: /login/i })).toBeInTheDocument()
  })
})
```

### Pattern: Multiple Providers

When component uses multiple context hooks, nest providers:

```typescript
render(
  <AuthProvider>
    <YearProvider>
      <CustomerManagementScreen />
    </YearProvider>
  </AuthProvider>
)
```

### Pattern: Provider Stack

Match the app's provider hierarchy:

```typescript
// App.tsx structure
<AuthProvider>
  <YearProvider>
    <AppProvider>
      <App />
    </AppProvider>
  </YearProvider>
</AuthProvider>

// Test should mirror this
render(
  <AuthProvider>
    <YearProvider>
      <AppProvider>
        <ComponentUnderTest />
      </AppProvider>
    </YearProvider>
  </AuthProvider>
)
```

## Debugging Provider Mismatches

### Error: "useAuth must be used within an AuthProvider"

**Checklist:**

1. **Provider wrapping exists?**

   ```typescript
   render(
     <AuthProvider>  // ← Is this here?
       <Component />
     </AuthProvider>
   )
   ```

2. **Import paths match?**

   ```typescript
   // Component file
   import { useAuth } from '@shared/hooks' // ← Path A

   // Test file
   import { AuthProvider } from '@shared/context' // ← Same location?
   ```

3. **No parallel implementations?**

   ```bash
   find src -name "useAuth.ts" -type f
   find src -name "AuthContext*" -type f
   # Should return ONLY ONE location each
   ```

4. **TypeScript compiled?**

   ```bash
   npx tsc --noEmit
   # 0 errors expected
   ```

### Debugging Steps

**Step 1:** Verify imports in component file:

```typescript
// LoginForm.tsx
import { useAuth } from '@shared/hooks' // ← Check this line
```

**Step 2:** Verify provider in test file:

```typescript
// LoginForm.test.tsx
import { AuthProvider } from '@shared/context' // ← Check this line
```

**Step 3:** Verify provider wraps component:

```typescript
render(
  <AuthProvider>
    <LoginForm ... />
  </AuthProvider>
)
```

**Step 4:** Check for duplicate implementations:

```bash
# If multiple files exist with same name → delete old ones
find src -name "useAuth.ts" -type f
```

## Verification Checklist

- [ ] Provider wraps component in test
- [ ] Import paths for hook and provider match (`@shared/hooks`, `@shared/context`)
- [ ] No duplicate context/hook implementations
- [ ] Test runs without provider mismatch error
- [ ] Provider stack matches app hierarchy

## Related Documentation

- [Context Provider/Hook Mismatch (Common Pitfall)](../../../documentation/common-pitfalls/frontend-api/context-provider-mismatch.md)
- [Frontend Architecture: Screen Organization](../../../documentation/architecture/frontend/architecture.md)
- [Testing Patterns & Mocking](./context-provider-testing-patterns.md)
- [Testing Best Practices](../fundamentals/testing-best-practices.md)
