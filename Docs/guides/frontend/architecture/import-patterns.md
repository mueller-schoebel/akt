# Frontend Import Patterns

Reference for correct import syntax across the three-layer architecture.

## Import by Context

### Within the Same Screen (Relative)

```typescript
// ✅ Sibling components in same screen
import { ItemForm } from '../ItemForm'
import { ItemList } from '../ItemList'
```

**Rule:** Use relative imports for components within the same screen folder.

### From @shared (Infrastructure)

```typescript
// ✅ Services: import from domain folder
import { itemService } from '@shared/services/item'
import { customerService } from '@shared/services/customer'
import { drawService } from '@shared/services/draw'

// ✅ Types: import named types
import type { Item, ItemCreate } from '@shared/types'

// ✅ Hooks & Contexts: import from barrel
import { useAuth } from '@shared/hooks'
import { useYear } from '@shared/context'
```

**Rules:**

- Services import from domain-specific folder: `@shared/services/{domain}`
- Types import from `@shared/types` (barrel)
- Hooks/Contexts import from `@shared/hooks` or `@shared/context` (barrels)

### From @screens (App.tsx Only)

```typescript
// ✅ Only in App.tsx for tab routing
import { ItemManagementScreen } from '@screens/ItemManagementScreen'
import { DrawScreen } from '@screens/DrawScreen'
import { AuthScreen } from '@screens/AuthScreen'
```

**Rule:** Only `App.tsx` imports screens using `@screens` alias.

### Between Screens (DO NOT)

```typescript
// ❌ Never import between screens
import { CustomerManagementScreen } from '@screens/CustomerManagementScreen'

// ✅ Instead: both screens import the shared service
import { customerService } from '@shared/services/customer'
```

**Rule:** Screens never import from each other. Share logic through `@shared/services`.

## Common Import Mistakes

| ❌ Wrong                                                  | ✅ Correct                                                    | Reason                                     |
| --------------------------------------------------------- | ------------------------------------------------------------- | ------------------------------------------ |
| `import itemService from '@shared/services'`              | `import { itemService } from '@shared/services/item'`         | Services are in domain folders, not barrel |
| `import { useAuth } from '@shared/context/AuthContext'`   | `import { useAuth } from '@shared/context'`                   | Use barrel export                          |
| `import { ItemForm } from './components/ItemForm'`        | `import { ItemForm } from '../ItemForm'`                      | Relative path is simpler within screen     |
| `import { ItemForm } from '@screens/...' in a component`  | `import { ItemForm } from '../ItemForm'`                      | Use relative within same screen            |
| `import CustomerService from '@shared/services/customer'` | `import { customerService } from '@shared/services/customer'` | Use named exports, not default             |

## Path Alias Configuration

**tsconfig.app.json:**

```json
{
  "compilerOptions": {
    "moduleResolution": "bundler",
    "paths": {
      "@shared": ["./src/shared"],
      "@shared/*": ["./src/shared/*"],
      "@screens": ["./src/screens"],
      "@screens/*": ["./src/screens/*"]
    }
  }
}
```

**vite.config.ts:**

```typescript
alias: {
  '@shared': path.resolve(__dirname, './src/shared'),
  '@screens': path.resolve(__dirname, './src/screens'),
}
```

## Styling Imports

### Design System Tokens & Utilities

```typescript
// ✅ Import token accessors from main barrel
import { getColor, getSpacing, getBorderRadius } from '@/shared/styles'

// ✅ Import style composition helpers
import { flexCenter, textTruncate, mergeStyles } from '@/shared/styles'

// ✅ Import component styles factory
import { createComponentStyles } from '@/shared/styles'

// ✅ Import theme object for complex needs
import { theme, type Theme } from '@/shared/styles'
```

**Rule:** Use direct imports from `@/shared/styles`, not intermediate paths.

### Colocated Component Styles

```typescript
// ✅ In MyComponent.tsx, import colocated styles
import { styles } from './MyComponent.styles'

// Then use: style={styles.propertyName}
```

**Pattern:**

```text
src/components/MyComponent/
├── MyComponent.tsx         // import { styles } from './MyComponent.styles'
├── MyComponent.styles.ts   // export const styles = createComponentStyles({...})
└── index.ts
```

**Rule:** Always keep styles file in same folder as component.

### Anti-Patterns

| ❌ Wrong                                              | ✅ Correct                                         | Why                               |
| ----------------------------------------------------- | -------------------------------------------------- | --------------------------------- |
| `import { getColor } from '@shared/styles/functions'` | `import { getColor } from '@shared/styles'`        | Use main barrel for consistency   |
| `import styles from './Component.styles'`             | `import { styles } from './Component.styles'`      | Use named export, not default     |
| `style={{ color: '#1e3c72' }}`                        | `style={{ color: getColor('primary') }}`           | Use token accessor, not hardcode  |
| Inline `style={{}}` in component                      | Extract to `Component.styles.ts` with token access | Keep styles colocated for clarity |

## Related Documentation

- [Design Tokens Guide](../styling/design-tokens-guide.md) — Using tokens
- [Component Styles Guide](../styling/component-styles-guide.md) — `.styles.ts` pattern
- [Styling Philosophy](../../../documentation/strategy/styling-philosophy.md) — Why this architecture

- [Frontend Folder Structure Reference](./folder-structure.md)
- [Extract Component to Screen](../component-refactoring/extract-component-to-screen.md)
