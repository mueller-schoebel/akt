# React Context Provider/Hook Mismatch

**Problem**: Component displays "Error: useAuth must be used within an AuthProvider" even though the provider wraps it correctly.

**Root Cause**: Context defined in two locations simultaneously. Component and provider use different context instances.

## Why This Happens

React Context creates a unique instance each time you define it. If you have:

```typescript
// OLD location: src/hooks/useAuth.ts
export const AuthContext = createContext()
export const useAuth = () => useContext(AuthContext)

// NEW location: src/shared/hooks/useAuth.ts
export const AuthContext = createContext() // ← DIFFERENT INSTANCE
export const useAuth = () => useContext(AuthContext)
```

Then:

- Component imports: `import { useAuth } from '@shared/hooks'` → Uses NEW instance
- Provider imports: `import { AuthProvider } from '../contexts'` → Uses OLD instance
- **Result**: Hook and provider reference different instances → Error at runtime

## How to Fix

### 1. Identify Duplicate Implementations

Search for all locations:

```bash
# Find all context definitions
find src -name "*Context*" -type f

# Find all useAuth implementations
find src -name "useAuth*" -type f

# Find all service implementations
find src -name "*Service.ts" -type f
```

### 2. Choose Canonical Location

Pick ONE location for each concern. Best practice: `@shared/`

```text
src/shared/
├── context/
│   ├── AuthContext/
│   │   ├── AuthContext.tsx      ← Provider component
│   │   ├── authContext.ts       ← Context definition
│   │   ├── useAuth.ts           ← Hook
│   │   └── index.ts             ← Barrel export
│   └── YearContext/
└── hooks/
    ├── useAuth.ts               ← Only here
    └── useLocalStorage.ts
```

### 3. Update All Imports

Find all files importing from old location:

```bash
grep -r "from .*contexts" src/      # Old contexts
grep -r "from .*hooks" src/         # Old hooks
grep -r "from .*services" src/      # Old services
```

Replace with canonical path:

```typescript
// OLD
import { useAuth } from '../../../hooks'
import { AuthProvider } from '../../../contexts'

// NEW
import { useAuth } from '@shared/hooks'
import { AuthProvider } from '@shared/context'
```

### 4. Update Barrel Exports

```typescript
// src/components/index.ts - Remove old references
// export { Login } from './Auth/Login/Login'
// MOVED TO: src/screens/AuthScreen

// Add comment for clarity
// Auth components migrated to @screens/AuthScreen
```

### 5. Delete Old Locations

**Critical**: Delete old directories completely. Don't leave stubs.

```bash
rm -rf src/hooks           # If fully migrated to @shared/hooks
rm -rf src/contexts        # If fully migrated to @shared/context
rm -rf src/services        # If fully migrated to @shared/services
```

**Why delete?** Prevents accidental imports from old locations. TypeScript will error on missed imports, forcing completeness.

### 6. Verify Consolidation

**TypeScript check:**

```bash
npx tsc --noEmit
# Should show 0 errors
```

**Import consistency:**

```bash
grep -r "@shared/hooks\|@shared/context" src/ --include="*.ts" --include="*.tsx"
# All imports should use @shared/* paths
```

**Test validation:**

```bash
npm test -- --run
# Provider-related errors should be gone
# Error pattern: "must be used within" = provider mismatch (if still happening)
```

## Verification Checklist

- [ ] All context/hook implementations consolidated to `@shared/`
- [ ] All imports updated to `@shared/*` paths
- [ ] Old directories deleted (not left as stubs)
- [ ] `npx tsc --noEmit` returns 0 errors
- [ ] `npm test` passes (no provider mismatch errors)
- [ ] Barrel exports updated in `/src/components/index.ts`

## Real Example: AuthContext Consolidation

**Before:**

```text
src/hooks/useAuth.ts              ← Instance A
src/contexts/AuthContext.tsx      ← Instance A
src/shared/hooks/useAuth.ts       ← Instance B
src/shared/context/AuthContext/   ← Instance B
```

**After:**

```text
src/shared/hooks/useAuth.ts       ← Single instance
src/shared/context/AuthContext/   ← Single instance
```

All components updated to import from `@shared/`, old directories deleted.

## Related Documentation

- [Frontend Architecture: Screen Organization](../../architecture/frontend/architecture.md)
- [Context Provider Testing](../../../guides/testing/component-testing/context-provider-testing.md)
- [Testing Best Practices](../../../guides/testing/fundamentals/testing-best-practices.md)
