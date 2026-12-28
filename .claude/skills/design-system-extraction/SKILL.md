---
name: design-system-extraction
description: Four-phase methodology for extracting scattered inline styles into a centralized, type-safe design token system. Use when refactoring components with many inline styles or setting up token-based theming.
---

# Design System Extraction & Refactoring

Use when:

- Refactoring codebase with scattered inline styles into centralized design system
- Setting up token-based styling architecture in existing project
- Extracting hardcoded values (colors, spacing) from components
- Building reusable design token infrastructure for future theming

Purpose:

This skill provides a **proven methodology** for systematically extracting inline styles into a production-ready design system with semantic tokens, type-safe accessors, and comprehensive documentation.

---

## When to Extract

**Extract when:**

- Inline `style={{}}` objects scattered across 10+ components
- Hardcoded hex colors or pixel values preventing theme support
- No single source of truth for design values
- Need consistency across similar components

**Don't extract when:**

- Only 1-2 components with styles (premature optimization)
- Highly custom, one-off styles unlikely to be reused
- Prototyping/exploration phase (wait for patterns to emerge)

---

## Extraction Pattern (4-Phase Approach)

### Phase 1: Token Foundation

**Create semantic token structure:**

```
src/shared/styles/tokens/
├── colors.ts          ← Brand palette (primary, success, error, background, text, etc.)
├── spacing.ts         ← 4px base scale (xs, sm, md, lg, xl, xxl)
├── typography.ts      ← Font sizes, weights, family
├── borderRadius.ts    ← Rounding scale
├── sizes.ts           ← Component heights (buttons, inputs)
├── shadows.ts         ← Elevation shadows
├── gradients.ts       ← Gradient definitions
├── zIndex.ts          ← Layering system
└── index.ts           ← Re-exports
```

**Each token file should:**

- Export TypeScript interface (ColorTokens, SpacingTokens, etc.)
- Export token object with values
- Have JSDoc explaining purpose
- Keep single concern (one token category)

**Example: colors.ts**

```typescript
export interface ColorTokens {
  primary: string
  primaryLight: string
  success: string
  error: string
  // ... rest of palette
}

export const colors: ColorTokens = {
  primary: '#1e3c72',
  primaryLight: '#2a5298',
  success: '#10b981',
  error: '#ef4444',
  // ...
}
```

### Phase 2: Token Accessors & Utilities

**Create utility layer:**

```
src/shared/styles/functions/
├── tokenAccessors.ts    ← getColor(), getSpacing(), etc. (type-safe)
├── styleComposers.ts    ← flexCenter(), textTruncate(), mergeStyles()
├── componentStyles.ts   ← createComponentStyles() factory
├── globalStyles.ts      ← Global CSS setup
└── index.ts             ← Re-exports
```

**Accessor functions provide type safety:**

```typescript
// Type-safe with IDE autocomplete
export function getColor(colorKey: keyof Theme['colors']): string {
  return theme.colors[colorKey]
}

// Usage prevents typos:
const color = getColor('primary') // ✅ Works
const color = getColor('primaryy') // ❌ TypeScript error
```

**Composition utilities eliminate boilerplate:**

```typescript
// Instead of repeating flex boilerplate
export function flexCenter(direction: 'row' | 'column' = 'row'): StyleObject {
  return {
    display: 'flex',
    flexDirection: direction,
    alignItems: 'center',
    justifyContent: 'center',
  }
}

// Usage: container: flexCenter('column')
```

### Phase 3: Component Style Extraction

**For each component with inline styles:**

1. **Create colocated `.styles.ts` file:**

```
src/components/MyComponent/
├── MyComponent.tsx
├── MyComponent.styles.ts        ← New
└── index.ts
```

2. **Extract styles using `createComponentStyles()` wrapper:**

```typescript
import { createComponentStyles, getSpacing, getColor } from '@/shared/styles'

export const styles = createComponentStyles({
  container: {
    padding: getSpacing('md'),
    backgroundColor: getColor('surface'),
  },
  title: {
    fontSize: 20,
    color: getColor('textPrimary'),
  },
})
```

3. **Update component to import and use:**

```typescript
import { styles } from './MyComponent.styles'

export function MyComponent() {
  return <div style={styles.container}>...</div>
}
```

**Batch extraction (multiple components):**

- Extract all components using same pattern
- Verify build after every 5-10 components
- No mixed inline + colocated styles in same component

### Phase 4: Documentation & Verification

**Create guides following documentation-writer pattern:**

- **Design Tokens Guide** (100 lines) — Token reference and usage
- **Component Styles Guide** (100 lines) — `.styles.ts` pattern and best practices
- **Style Composition Guide** (120 lines) — Advanced patterns
- **Styling Philosophy** (100 lines) — Why this architecture

**Verification checklist:**

- [ ] Build passes without errors
- [ ] All components using token accessors (no hardcoded values)
- [ ] No orphaned CSS files or inline styles remaining
- [ ] Type checking clean (TSC passes)
- [ ] Lint clean (ESLint + Markdownlint)
- [ ] Tests pass
- [ ] Documentation complete and linked

---

## Best Practices

### 1. Use Semantic Token Names

```typescript
// ✅ Semantic (describes purpose)
;(primary, success, error, textPrimary, background)

// ❌ Implementation-focused (describes value)
;(blue1, blue2, blue3, darkGray, lightGray)
```

**Why:** Supports future theming without renaming tokens.

### 2. Group Related Utilities Together

```typescript
// ✅ Related utilities in one file
;(flexCenter, flexSpaceBetween) // → styleComposers.ts

// ❌ Scattered across files
;(flexCenter in utilA, flexSpaceBetween in utilB)
```

### 3. Keep Component Styles Colocated

```typescript
// ✅ Colocated
src/components/Button/
├── Button.tsx
├── Button.styles.ts
└── index.ts

// ❌ Scattered
src/components/Button/Button.tsx
src/styles/components/Button.css
```

**Why:** Easier to locate, delete together, review as unit.

### 4. Avoid Inline Styles in Components

```typescript
// ✅ Extract to .styles.ts
<div style={styles.container}>

// ❌ Inline styles
<div style={{ padding: 16, marginBottom: 8 }}>
```

**Exception:** Single token accessor is acceptable for minor adjustments:

```typescript
<span style={{ marginBottom: getSpacing('sm') }}>Small text</span>
```

---

## Common Mistakes to Avoid

| ❌ Mistake                                | ✅ Solution                          | Impact                               |
| ----------------------------------------- | ------------------------------------ | ------------------------------------ |
| Hardcoded hex colors in styles            | Use `getColor()` accessor            | Breaks theming, design drift         |
| Utilities file grows > 300 lines          | Split into atomic modules            | Hard to maintain, find code          |
| Inline styles scattered in components     | Extract to `.styles.ts`              | Orphaned CSS, hard to refactor       |
| Missing language tags in markdown         | Add language: ` ```typescript `      | Broken syntax highlighting           |
| README.md in documentation subdirectories | Remove (project policy)              | Not discoverable, breaks conventions |
| No JSDoc on token interfaces              | Add documentation                    | Developers don't know token purpose  |
| Using wrong import path                   | Import from `@/shared/styles` barrel | Inconsistent, harder to refactor     |

---

## Verification Steps

**After extraction, verify:**

1. **Build passes:** `npm run build` (0 errors)
2. **Types check:** `npx tsc -b --noEmit` (0 errors)
3. **Lint clean:** `npm run lint` (0 errors in modified files)
4. **Docs lint:** `npm run lint:docs:fix` (0 errors)
5. **Tests pass:** `npm run test` (all passing)
6. **No hardcoded values:** `grep -r "color: '#" src/` (empty result)
7. **No orphaned CSS:** Check old CSS files are deleted/empty

---

## Tools & Resources

- **TypeScript:** Type-safe token access via `keyof Theme['colors']`
- **React:** Inline `style={}` prop for component styles
- **Ant Design:** ConfigProvider for theme integration
- **Markdownlint:** Validates markdown formatting

---

## Related Documentation

- [Design Tokens Guide](../../../Docs/guides/frontend/styling/design-tokens-guide.md) — Token reference
- [Component Styles Guide](../../../Docs/guides/frontend/styling/component-styles-guide.md) — Pattern details
- [Styling Philosophy](../../../Docs/documentation/strategy/styling-philosophy.md) — Architecture rationale
- [Import Patterns](../../../Docs/guides/frontend/architecture/import-patterns.md) — Import guidelines
