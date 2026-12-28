# File Structure

## 📁 Current Design System Structure

### Design System Foundation

```text
src/shared/styles/
├── index.ts                     ← Central export (all imports go here)
├── theme.ts                     ← Theme composition + Ant Design setup
├── utilities.ts                 ← Re-export hub (use individual imports instead)
│
├── tokens/                      ← Design definitions (atomic tokens)
│   ├── colors.ts                ← Semantic color palette
│   ├── spacing.ts               ← 4px base scale (xs-xxl)
│   ├── typography.ts            ← Font sizes, weights, family
│   ├── borderRadius.ts          ← Corner rounding scale
│   ├── sizes.ts                 ← Component heights/sizes
│   ├── shadows.ts               ← Elevation shadows
│   ├── gradients.ts             ← Gradient definitions
│   ├── zIndex.ts                ← Layering system
│   └── index.ts                 ← Token exports
│
├── functions/                   ← Utility functions (atomic modules)
│   ├── tokenAccessors.ts        ← getColor(), getSpacing(), etc.
│   ├── styleComposers.ts        ← flexCenter(), textTruncate(), etc.
│   ├── globalStyles.ts          ← Global CSS setup
│   ├── componentStyles.ts       ← createComponentStyles() factory
│   └── index.ts                 ← Function exports
│
└── globals/                     ← Global CSS injection
    ├── globalStyles.ts          ← Global CSS + injection function
    └── index.ts                 ← Export point
```

### Component Styles Pattern

Every component that uses styles follows this structure:

```text
src/components/ComponentName/
├── ComponentName.tsx
├── ComponentName.styles.ts      ← Colocated styles (NEW)
├── ComponentName.test.tsx
└── index.ts
```

**Example:** FormErrorAlert

```text
src/shared/components/FormErrorAlert/
├── FormErrorAlert.tsx
├── FormErrorAlert.styles.ts     ← { styles } export
├── index.ts
```

## Changes from Previous Structure

### Deleted

❌ Global CSS files (`App.css`, `index.css` content moved to global styles)  
❌ Scattered component-specific CSS files

### Created (Atomized)

✅ `tokens/` directory with 8 semantic token files  
✅ `functions/` directory with 4 utility modules  
✅ `globals/` directory for global CSS  
✅ 27+ `Component.styles.ts` colocated files

### Updated

✅ `main.tsx` - Theme + global styles injection  
✅ `theme.ts` - Centralized token composition  
✅ `utilities.ts` - Refactored to pure re-export hub

## Import Strategy

### For Component Usage

```typescript
// ✅ DO - Direct imports (most common)
import { getColor, getSpacing, flexCenter } from '@/shared/styles'

// ⚠️ Avoid - Re-export hub (for backward compatibility only)
import { ... } from '@/shared/styles/utilities'
```

### For Token Definitions (Reference Only)

```typescript
// Access all tokens at once
import { theme, type Theme } from '@/shared/styles'

// Or individual token categories
import { colors, spacing, typography } from '@/shared/styles/tokens'
```

## Scalability

This structure scales to support:

- **Dark mode:** Add `tokens-dark.ts`, switch via context
- **Theming:** CSS custom properties layer on top
- **Variants:** Multiple token sets per brand
- **Plugins:** Custom token categories without core changes

See: [Styling Philosophy](../../../strategy/styling-philosophy.md) for architecture rationale.
