# Design System Implementation

## 🏗️ Implementation Status

**Complete:** Token-based architecture with 27+ components refactored to colocated `.styles.ts` files.

### Architecture Overview

```text
src/shared/styles/
├── tokens/              ← Design definitions
├── functions/           ← Token accessors (getColor, getSpacing, etc.)
├── globals/             ← Global CSS setup
└── theme.ts             ← Composes tokens for Ant Design
```

### 1. Token Foundation

All design values are defined as semantic tokens in `src/shared/styles/tokens/`:

- **colors.ts** — Brand palette (primary, success, error, etc.)
- **spacing.ts** — 4px base scale (xs, sm, md, lg, xl, xxl)
- **typography.ts** — Font sizes, weights, family
- **borderRadius.ts** — Rounding scale
- **sizes.ts** — Component heights (buttons, inputs)
- **shadows.ts** — Elevation depths
- **gradients.ts** — Gradient definitions
- **zIndex.ts** — Layering system

**Why:** Single source of truth enables consistency, prevents hardcoded values, supports future theming.

### 2. Theme Configuration

**File:** `App/Frontend/src/main.tsx`

```typescript
import { ConfigProvider } from 'antd'
import { createAntDesignTheme, injectGlobalStyles } from '@/shared/styles'

// Inject global CSS (resets, body styles)
injectGlobalStyles()

// Apply design tokens to Ant Design components
const root = ReactDOM.createRoot(document.getElementById('root')!)
root.render(
  <ConfigProvider theme={createAntDesignTheme()}>
    <App />
  </ConfigProvider>
)
```

This automatically integrates:

- ✅ Brand colors throughout Ant Design components
- ✅ Typography scaling (headings, body text)
- ✅ Spacing consistency
- ✅ Border radius and shadows

### 3. Component Styles Pattern

Every component uses a colocated `.styles.ts` file with `createComponentStyles()`:

```text
src/components/MyComponent/
├── MyComponent.tsx
├── MyComponent.styles.ts      ← Type-safe style definitions
└── index.ts
```

**Example:**

```typescript
// MyComponent.styles.ts
import { createComponentStyles, getSpacing, getColor } from '@/shared/styles'

export const styles = createComponentStyles({
  container: {
    padding: getSpacing('md'),
    backgroundColor: getColor('surface'),
  },
})

// MyComponent.tsx
import { styles } from './MyComponent.styles'

export function MyComponent() {
  return <div style={styles.container}>Content</div>
}
```

**Benefits:**

- Type-safe token access
- Prevents hardcoded values
- Enables IDE autocomplete
- Colocation for easy maintenance

### 4. Token Accessor Functions

Use type-safe helpers instead of hardcoding values:

```typescript
import { getColor, getSpacing, getBorderRadius } from '@/shared/styles'

// Type-safe access (autocomplete, validation)
const color = getColor('primary') // '#1e3c72'
const padding = getSpacing('md') // 16
const radius = getBorderRadius('lg') // 12
```

### 5. Style Composition Utilities

Reusable functions for common patterns:

```typescript
import { flexCenter, textTruncate, mergeStyles } from '@/shared/styles'

export const styles = createComponentStyles({
  centered: flexCenter('column'), // Centered flex layout
  truncated: textTruncate(), // Single-line ellipsis
  merged: mergeStyles(base, override), // Combine objects
})
```

## Ant Design Integration

Design tokens automatically convert to Ant Design's theme format via `createAntDesignTheme()`:

- `colorPrimary` ← `theme.colors.primary`
- `fontSize` ← `theme.typography.fontSize`
- `borderRadius` ← `theme.borderRadius.md`
- `controlHeight` ← `theme.sizes.buttonHeight`

This ensures custom components and Ant Design components share the same design language.

## Global Styles

Global CSS (resets, body styles, scrollbar) is injected via `injectGlobalStyles()` in `main.tsx`:

- HTML/body resets
- Root container styling
- Text selection appearance
- Scrollbar theming

See: `src/shared/styles/globals/globalStyles.ts`
