# Styling Philosophy: Colocated Components + Design Tokens

**Why:** Single source of truth for design values, type-safe token access, and easy maintenance.

## The Problem We Solve

**Before:** Scattered styles

- Global CSS files with hundreds of classes
- Hardcoded hex values, pixel sizes scattered everywhere
- Difficult refactoring (change color → find all references)
- Design drift, inconsistency

**After:** Centralized + colocated

- All design values in semantic tokens
- Component styles live with components (`.styles.ts` files)
- Token accessors prevent hardcoding
- Global changes propagate automatically

## Core Principles

### 1. Single Source of Truth

Design tokens in `/shared/styles/tokens/` define all values. Change one token → updates everywhere.

### 2. Colocation

```text
ItemForm/
├── ItemForm.tsx
├── ItemForm.styles.ts      ← Styles next to component
└── index.ts
```

Benefits: Easy to locate, atomic edits, no orphaned CSS, reviewable together.

### 3. Type-Safe Token Access

```typescript
// ✅ Type-safe (IDE catches errors)
color: getColor('primary')

// ❌ Fragile (hardcoded)
color: '#1e3c72'
```

### 4. Composition Over Repetition

```typescript
// ✅ Reusable
container: centeredColumn // one shared object

// ❌ Boilerplate
container: {
  display: 'flex',
  flexDirection: 'column',
  alignItems: 'center',
  justifyContent: 'center',
}
```

### 5. Semantic Naming

```typescript
// ✅ Purpose-driven
submitButton: { ... }

// ❌ Implementation-focused
btn_primary: { ... }
```

## Architecture

```text
src/shared/styles/
├── tokens/              ← Design definitions (colors, spacing, typography)
├── functions/           ← Token accessors (getColor, getSpacing, etc.)
└── globals/             ← Global CSS resets
```

**Data Flow:** Design Tokens → Token Accessors → Component Styles → Components

## Implementation Status

✅ **Complete:**

- Token structure (8 token categories)
- 27+ components refactored to `.styles.ts`
- Accessor functions (type-safe)
- Ant Design integration

🔄 **Future:**

- Dark mode via token switching
- CSS custom properties for runtime theming

## Related Guides

- [Component Styles Guide](../../guides/frontend/styling/component-styles-guide.md) — How to create component styles
- [Style Composition Guide](../../guides/frontend/styling/style-composition-guide.md) — Advanced patterns
- [Design Tokens Guide](../../guides/frontend/styling/design-tokens-guide.md) — Token reference
- [File Structure](../architecture/design-system/implementation/file-structure.md) — Current structure
