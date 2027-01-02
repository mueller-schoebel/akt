# Style Composition & Advanced Patterns

**Reference:** Advanced styling patterns: variants, shared fragments and conditional styles.

## Conditional Styles

Merge styles dynamically at runtime for variants and states.

```typescript
interface ButtonProps {
  variant?: 'primary' | 'secondary'
  disabled?: boolean
}

export function Button({ variant = 'primary', disabled }: ButtonProps) {
  const variantStyle = variant === 'primary'
    ? styles.buttonPrimary
    : styles.buttonSecondary

  const stateStyle = disabled ? styles.disabled : null

  const combined = { ...styles.buttonBase, ...variantStyle, ...stateStyle }

  return (
    <button style={combined} disabled={disabled}>
      Click me
    </button>
  )
}
```

## Style Definition Patterns

### Base + Variants

```typescript
export const styles = createComponentStyles({
  // Base styles
  buttonBase: {
    padding: `${getSpacing('sm')}px ${getSpacing('md')}px`,
    borderRadius: getBorderRadius('md'),
    cursor: 'pointer',
    transition: 'all 0.2s',
  },

  // Variants
  buttonPrimary: {
    backgroundColor: getColor('primary'),
    color: getColor('surface'),
  },

  buttonSecondary: {
    backgroundColor: getColor('surfaceVariant'),
    color: getColor('textPrimary'),
  },
})
```

### Shared Fragments

```typescript
export const styles = createComponentStyles({
  card: {
    ...centeredColumn, // plain style object
    padding: getSpacing('lg'),
    backgroundColor: getColor('surface'),
    borderRadius: getBorderRadius('md'),
    boxShadow: getShadow('md'),
  },
})
```

## Advanced Troubleshooting

**Q: How do I pass styles to Ant Design components?**

A: Some Ant Design components accept `styles` prop instead of `style`:

```typescript
<Button style={styles.button}>       {/* Standard style prop */}
<Input style={styles.input} />       {/* Works for most */}
<Statistic valueStyle={styles.value} />  {/* Custom props */}
```

**Q: Can I use CSS-in-JS libraries?**

A: Not needed - token-based approach is sufficient. Avoid styled-components overhead.

**Q: How to handle responsive styles?**

A: Use media queries in style objects (still recommended in Docs):

```typescript
title: {
  fontSize: getTypography('fontSizeHeading2'),
  '@media (max-width: 768px)': {
    fontSize: getTypography('fontSizeHeading3'),
  }
}
```

## Related Guides

- [Component Styles Pattern](./component-styles-guide.md) - Basic pattern
- [Design Tokens Guide](./design-tokens-guide.md) - Token reference
- [Styling Philosophy](../../../documentation/strategy/styling-philosophy.md) - Architecture
