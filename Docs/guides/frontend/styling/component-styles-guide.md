# Component Styles Pattern

**Quick Reference:** All components use colocated `.styles.ts` files with `createComponentStyles()`. This keeps styles with components and ensures type safety.

## Folder Structure

Every component with styles follows this structure:

```text
src/components/MyComponent/
├── MyComponent.tsx
├── MyComponent.styles.ts      ← Colocated styles
├── MyComponent.test.tsx
└── index.ts                   ← Barrel export
```

## Creating Component Styles

### Step 1: Create `.styles.ts` File

**MyComponent.styles.ts:**

```typescript
import { createComponentStyles, getSpacing, getColor } from '@/shared/styles'

export const styles = createComponentStyles({
  // Semantic naming - not element names
  container: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    padding: getSpacing('md'),
    backgroundColor: getColor('background'),
  },

  title: {
    fontSize: 20,
    fontWeight: 700,
    color: getColor('textPrimary'),
    marginBottom: getSpacing('sm'),
  },
})
```

### Step 2: Use in Component

**MyComponent.tsx:**

```typescript
import { styles } from './MyComponent.styles'

export function MyComponent() {
  return (
    <div style={styles.container}>
      <h1 style={styles.title}>Title</h1>
    </div>
  )
}
```

## Best Practices

### 1. Use Semantic Names

✅ **DO:**

```typescript
container: { ... },
title: { ... },
submitButton: { ... },
```

❌ **DON'T:**

```typescript
div1: { ... },
h1_style: { ... },
btn: { ... },
```

### 2. Use Token Accessors

✅ **DO:**

```typescript
padding: getSpacing('md'),
color: getColor('primary'),
```

❌ **DON'T:**

```typescript
padding: 16,           // Hardcoded
color: '#1e3c72',      // Breaks design system
```

### 3. Avoid Inline Styles

✅ **DO:**

```typescript
// In MyComponent.tsx
<div style={styles.card}>Content</div>
```

❌ **DON'T:**

```typescript
<div style={{ padding: 16 }}>Content</div>
```

## Common Mistakes

**Q: TypeScript error on style object?**  
A: Wrap definitions in `createComponentStyles()`:

```typescript
// ✅ Correct
export const styles = createComponentStyles({ ... })

// ❌ Wrong
export const styles = { ... }
```

**Q: Styles not updating?**  
A: Rebuild: `npm run build`

## Next Steps

- [Style Composition](./style-composition-guide.md) - Advanced patterns
- [Design Tokens Guide](./design-tokens-guide.md) - Token reference
- [Import Patterns](../architecture/import-patterns.md) - Import guidelines
