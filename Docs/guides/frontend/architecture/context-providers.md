# Frontend Context Provider Guide

Patterns for implementing and debugging React context providers.

## Single Source of Truth

Each context implemented in exactly ONE location within `@shared/`:

```text
src/shared/context/
├── AuthContext/
│   ├── AuthContext.tsx          # Provider component
│   ├── authContext.ts           # Context definition
│   ├── useAuth.ts               # Custom hook
│   └── index.ts                 # Barrel export
├── YearContext/
│   ├── YearContext.tsx
│   ├── yearContext.ts
│   ├── useYear.ts
│   └── index.ts
└── index.ts                     # Root barrel
```

## Context Implementation Pattern

```typescript
// src/shared/context/AuthContext/authContext.ts
import { createContext } from 'react'
import type { Auth } from '@shared/types'

export const AuthContext = createContext<Auth | undefined>(undefined)
```

```typescript
// src/shared/context/AuthContext/AuthContext.tsx
import { ReactNode } from 'react'
import { AuthContext } from './authContext'
import type { Auth } from '@shared/types'

export function AuthProvider({ children, auth }: { children: ReactNode; auth: Auth }) {
  return <AuthContext.Provider value={auth}>{children}</AuthContext.Provider>
}
```

```typescript
// src/shared/context/AuthContext/useAuth.ts
import { useContext } from 'react'
import { AuthContext } from './authContext'

export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth must be used within AuthProvider')
  return auth
}
```

```typescript
// src/shared/context/AuthContext/index.ts
export { AuthProvider } from './AuthContext'
export { useAuth } from './useAuth'
```

## Using in Components

```typescript
import { useAuth } from '@shared/context'

export function MyComponent() {
  const { user, isLoggedIn } = useAuth()
  return <div>{user?.email}</div>
}
```

## Provider Wrapping in Tests

```typescript
import { AuthProvider } from '@shared/context'

describe('MyComponent', () => {
  it('renders with auth', () => {
    render(
      <AuthProvider auth={{ user: { email: 'test@example.com' }, isLoggedIn: true }}>
        <MyComponent />
      </AuthProvider>
    )
  })
})
```

## Debugging Provider Mismatches

**Error:** `useAuth must be used within an AuthProvider`

**Root Causes:**

1. **Missing provider wrapper** – Component rendered without provider
2. **Wrong context instance** – Component and provider from different locations
3. **Multiple implementations** – Duplicate context files

**Solution Checklist:**

✅ Verify component imports:

```typescript
import { useAuth } from '@shared/context' // ← correct
// ❌ NOT: import { useAuth } from './context/useAuth'
```

✅ Verify test wraps component:

```typescript
<AuthProvider auth={...}>
  <MyComponent />
</AuthProvider>
```

✅ Delete old/parallel implementations:

```bash
find . -name '*Context.tsx' -path '*/components/*'  # Search for duplicates
```

✅ Check App.tsx provider stack:

```typescript
<AuthProvider>
  <YearProvider>
    <AppProvider>
      <App />
    </AppProvider>
  </YearProvider>
</AuthProvider>
```

## App.tsx Provider Setup

```typescript
import { AuthProvider } from '@shared/context'
import { YearProvider } from '@shared/context'
import { AppProvider } from '@shared/context'

export function App() {
  return (
    <AuthProvider>
      <YearProvider>
        <AppProvider>
          {/* Tab content here */}
        </AppProvider>
      </YearProvider>
    </AuthProvider>
  )
}
```

**Order matters:** Outer providers wrap inner ones. Inner providers can use outer hooks.

## Related Documentation

- [Frontend Folder Structure Reference](./folder-structure.md)
- [Import Patterns Guide](./import-patterns.md)
- [Context Provider/Hook Mismatch (Common Pitfall)](../../../documentation/common-pitfalls/frontend-api/context-provider-mismatch.md)
- [Testing Context Providers](../../testing/component-testing/context-provider-testing.md)
