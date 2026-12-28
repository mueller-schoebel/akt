# Ant Design Testing Pitfalls

**TL;DR:** German locale uses `.` for thousands separator (e.g., `9.999,99`), Ant Design classes are `ant-btn-loading` not `ant-spin`, and text split across elements breaks regex matchers. Use container queries or flexible matching.

---

## German Locale Formatting (de-DE)

### The Problem

de-DE locale formats numbers differently than English:

- **US:** `9,999.99` (comma separator, dot decimal)
- **de-DE:** `9.999,99` (dot separator, comma decimal)

Regexes that work in English fail:

```typescript
// ❌ WRONG: Assumes US format
expect(screen.getByText(/9999,99 €/)).toBeInTheDocument()

// ✓ RIGHT: Escape the dot separator
expect(screen.getByText(/9\.999,99 €/)).toBeInTheDocument()
```

### Solution

Always escape dots in locale-formatted numbers:

```typescript
// Price: 19.99 EUR
expect(screen.getByText(/19,99 €/)).toBeInTheDocument() // ✓ No dot needed here

// Price: 9999.99 EUR (thousands separator added by de-DE)
expect(screen.getByText(/9\.999,99 €/)).toBeInTheDocument() // ✓ Escape!
```

---

## Ant Design CSS Classes

### The Problem

Guessing Ant Design class names leads to brittle tests:

```typescript
// ❌ WRONG: This doesn't exist
expect(submitButton.parentElement?.querySelector('.ant-spin')).toBeInTheDocument()

// ✓ RIGHT: Use actual Ant Design class
expect(submitButton).toHaveClass('ant-btn-loading')
```

### Solution

**Always inspect actual HTML:**

1. Render component in browser DevTools
2. Right-click element → Inspect
3. Copy exact class name from `class=""` attribute
4. Use in test

Common correct classes:

- Loading state: `ant-btn-loading` (not `ant-spin` or `ant-button-loading`)
- Alert: `ant-alert-error` (not `ant-alert--error`)
- Tag: `ant-tag` (not `ant-badge`)

---

## Text Split Across Elements

### The Problem

Ant Design's `<Text>` component wraps content, breaking regex matchers:

```typescript
// Component renders:
// <Text strong>9.999,99</Text> + " €"
// Result: "9.999" + "," + "99" + " €"

// ❌ WRONG: Text matcher fails
expect(screen.getByText(/9\.999,99 €/)).toBeInTheDocument();
// Error: Unable to find an element with the text

// ✓ RIGHT: Use flexible matcher
const { container } = render(<PricesRenderer unitPrice={9999.99} />);
expect(container.textContent).toContain('9.999,99');
```

### Why It Happens

```html
<!-- What we write -->
<PricesRenderer unitPrice="{9999.99}" />

<!-- What Ant Design renders -->
<div>
  <span class="ant-typography">
    <strong>9.999,99</strong>
  </span>
  <span> €</span>
  <!-- ← Split! -->
</div>
```

The price is wrapped in multiple elements, so the full text "9.999,99 €" doesn't exist in a single node.

### Solution

Use container query or `textContent`:

```typescript
const { container } = render(
  <PricesRenderer unitPrice={9999.99} />
);

// Check entire container text
expect(container.textContent).toContain('9.999,99 €');

// OR use flexible matcher
expect(screen.getByText(/9\.999/)).toBeInTheDocument();
```

---

## Summary Table

| Issue          | Wrong ❌                 | Right ✓                             |
| -------------- | ------------------------ | ----------------------------------- |
| **Locale**     | `/9999,99/`              | `/9\.999,99/` (escape dot)          |
| **Classes**    | `.ant-spin`              | `.ant-btn-loading` (inspect first)  |
| **Split text** | `getByText(/full text/)` | `container.textContent.toContain()` |

---

## Related Documentation

- [Testing Dumb Components](../../../guides/testing/component-testing/testing-dumb-components.md) — Core testing strategy
- [Docs/Common-Pitfalls/](../../common-pitfalls) — Other known issues
