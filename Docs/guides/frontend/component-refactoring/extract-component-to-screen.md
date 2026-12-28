# Extract Component to Screen

Quick reference for moving a component from tab structure to dedicated screen folder.

## When to Extract?

Extract to a screen when:

- Component is a complete feature/domain (e.g., "manage items", "run draw")
- Component is referenced directly in `App.tsx` tabs
- Component would benefit from co-located child components and services
- Goal is to improve discoverability and maintainability

## Step-by-Step Process

### 1. Create Screen Folder

```bash
mkdir -p src/screens/MyNewScreen
mkdir -p src/screens/MyNewScreen/components
touch src/screens/MyNewScreen/MyNewScreen.tsx
touch src/screens/MyNewScreen/index.ts
```

### 2. Move Child Components

Move related components into the screen's `components/` folder:

```bash
# Before
src/components/Tabs/MyDomain/
├── MyList.tsx
└── MyForm.tsx

# After
src/screens/MyNewScreen/components/
├── MyList/
│   ├── MyList.tsx
│   └── index.ts
├── MyForm/
│   ├── MyForm.tsx
│   └── index.ts
└── index.ts
```

### 3. Create Wrapper Component

In `src/screens/MyNewScreen/MyNewScreen.tsx`:

```typescript
import { MyList } from './components'

export function MyNewScreen() {
  return <MyList />
}
```

### 4. Set Up Barrel Exports

**Component index.ts** (export individual component):

```typescript
// src/screens/MyNewScreen/components/MyList/index.ts
export { MyList } from './MyList'
```

**Components index.ts** (re-export all from folder):

```typescript
// src/screens/MyNewScreen/components/index.ts
export { MyList } from './MyList'
export { MyForm } from './MyForm'
```

**Screen index.ts** (export screen):

```typescript
// src/screens/MyNewScreen/index.ts
export { MyNewScreen } from './MyNewScreen'
```

### 5. Update Imports

**In component files, use @shared for infrastructure:**

```typescript
import { useYear } from '@shared/context'
import { itemService } from '@shared/services/item'
import type { Item } from '@shared/types'
```

**Within screen, use relative imports:**

```typescript
import { MyList } from '../MyList'
import { MyForm } from '../MyForm'
```

### 6. Update App.tsx

**Change this:**

```typescript
import { MyOldComponent } from './components/Tabs/MyDomain'

<TabPane tab="My Domain">
  <MyOldComponent />
</TabPane>
```

**To this:**

```typescript
import { MyNewScreen } from '@screens/MyNewScreen'

<TabPane tab="My Domain">
  <MyNewScreen />
</TabPane>
```

### 7. Delete Old Files

```bash
rm -rf src/components/Tabs/MyDomain
```

## Import Pattern Rules

| Context                | Pattern    | Example                                               |
| ---------------------- | ---------- | ----------------------------------------------------- |
| Same screen            | Relative   | `import { MyList } from '../MyList'`                  |
| @shared infrastructure | Path alias | `import { itemService } from '@shared/services/item'` |
| In App.tsx only        | Path alias | `import { MyNewScreen } from '@screens/MyNewScreen'`  |
| Between screens        | ❌ Never   | Use `@shared/services` instead                        |

## Verification Checklist

- [ ] Screen folder created with correct structure
- [ ] All components moved and have barrel exports
- [ ] Wrapper component (`MyNewScreen.tsx`) created
- [ ] All imports use `@shared/*` for infrastructure
- [ ] All imports use relative paths within screen
- [ ] App.tsx updated with new import and screen component
- [ ] Old component files deleted
- [ ] `npm run build` succeeds with no new errors

## Related Documentation

- [Extract Atomic Dumb Components](extract-atomic-components.md) – Extracting small reusable components within screens
- [Frontend Architecture](../../../documentation/architecture/frontend/architecture.md) – 3-layer model overview
- [Path Aliases](../../../documentation/architecture/frontend/architecture.md#path-aliases) – How resolve paths work
