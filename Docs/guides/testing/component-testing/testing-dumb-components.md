# Testing Dumb (Presentational) Components

**TL;DR:** Test dumb components by validating all prop combinations, callbacks, and edge cases. Target: ≥80% coverage, clear test names, resilient to refactoring.

---

## What Are Dumb Components?

Dumb components (presentational or pure components):

- Accept **only props** (no hooks except for children/ReactNode)
- No services, context, or business logic
- No state management
- Render based solely on input props
- Call callbacks when user interacts

**Examples:** FormActionButtons, ContactRenderer, PricesRenderer, StatusCell

---

## Testing Strategy

### 1. Test All Prop Combinations

Never test just the happy path. Cover:

- With/without optional props
- Null vs undefined vs empty string
- Different data types (numbers, strings, arrays, objects)
- Edge cases (0, negative numbers, very long strings)

```typescript
describe('PricesRenderer', () => {
  it('renders default when no props', () => {
    render(<PricesRenderer />);
    expect(screen.getByText('-')).toBeInTheDocument();
  });

  it('displays unit price', () => {
    render(<PricesRenderer unitPrice={19.99} />);
    expect(screen.getByText(/19,99 €/)).toBeInTheDocument();
  });

  it('handles both unit and total price', () => {
    render(<PricesRenderer unitPrice={19.99} totalPrice={99.95} />);
    expect(screen.getByText(/19,99 €/)).toBeInTheDocument();
    expect(screen.getByText(/99,95 € \(ges\.\)/)).toBeInTheDocument();
  });

  it('handles zero and large values', () => {
    render(<PricesRenderer unitPrice={0} />);
    render(<PricesRenderer unitPrice={9999.99} />);
  });
});
```

### 2. Validate Callbacks

Mock callbacks and verify they're called with correct arguments:

```typescript
it('calls onRemove when confirmed', async () => {
  const handleRemove = vi.fn();
  const user = userEvent.setup();
  render(
    <WinningNumbersRenderer
      winningNumbers={[{ id: 1, number: 5, year: 2024 }]}
      onRemove={handleRemove}
    />
  );

  await user.click(screen.getByText(/5/));
  await user.click(await screen.findByRole('button', { name: /ja/i }));
  expect(handleRemove).toHaveBeenCalledWith(1);
});

it('does NOT call onRemove when cancelled', async () => {
  const handleRemove = vi.fn();
  const user = userEvent.setup();
  render(
    <WinningNumbersRenderer
      winningNumbers={[{ id: 1, number: 5, year: 2024 }]}
      onRemove={handleRemove}
    />
  );

  await user.click(screen.getByText(/5/));
  await user.click(screen.getByRole('button', { name: /nein/i }));
  expect(handleRemove).not.toHaveBeenCalled();
});
```

### 3. Test Conditional Rendering

Cover all branches:

```typescript
it('shows empty state', () => {
  render(<BlocksRenderer blocks={[]} />);
  expect(screen.getByText('Keine Blöcke')).toBeInTheDocument();
});

it('displays items and respects limit', () => {
  const blocks = [
    { id: 1, block_name: 'A', quantity: 1 },
    { id: 2, block_name: 'B', quantity: 1 },
    { id: 3, block_name: 'C', quantity: 1 },
    { id: 4, block_name: 'D', quantity: 1 },
  ];
  render(<BlocksRenderer blocks={blocks} maxItemsDisplay={3} />);
  expect(screen.queryByText(/Block D/)).not.toBeInTheDocument();
  expect(screen.getByText(/\+1 mehr/)).toBeInTheDocument();
});
```

---

## Test File Template

```typescript
import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { YourComponent } from './YourComponent';

describe('YourComponent', () => {
  it('renders default state', () => {
    render(<YourComponent onAction={vi.fn()} />);
    expect(screen.getByText(/expected/i)).toBeInTheDocument();
  });

  it('renders with custom props', () => {
    render(<YourComponent customLabel="Test" onAction={vi.fn()} />);
    expect(screen.getByText('Test')).toBeInTheDocument();
  });

  it('calls callback with correct payload', async () => {
    const handleAction = vi.fn();
    const user = userEvent.setup();
    render(<YourComponent onAction={handleAction} />);
    await user.click(screen.getByRole('button'));
    expect(handleAction).toHaveBeenCalledWith('payload');
  });

  it('handles empty data gracefully', () => {
    render(<YourComponent items={[]} onAction={vi.fn()} />);
    expect(screen.getByText(/no items/i)).toBeInTheDocument();
  });
});
```

---

## Checklist

- [ ] Test all prop combinations (not just happy path)
- [ ] Mock and verify all callbacks
- [ ] Test all conditional branches
- [ ] Cover edge cases (null, undefined, 0, empty, large values)
- [ ] ≥80% coverage
- [ ] Use `getByRole` over `getByText` where possible
- [ ] Tests survive refactoring (not brittle)

---

## Related Guides

- [Unit Testing](../fundamentals/unit-testing.md) — General unit testing practices
- [Testing Ant Design Components](../../../documentation/common-pitfalls/testing/ant-design-testing.md) — Locale & class name pitfalls
- [Extract Atomic Components](../../frontend/component-refactoring/extract-atomic-components.md) — Creating dumb components
- [Testing Best Practices](../fundamentals/testing-best-practices.md) — Naming, AAA pattern, debugging
