---
name: testing-dumb-components
description: Patterns and known pitfalls for testing presentational React/Ant Design components — locale number formatting, Ant Design class names, split text, and confirmation dialogs. Use when writing unit tests for props-only components.
---

# Testing Dumb (Presentational) Components

Use when:

- Testing components that accept only props (no hooks/services)
- Testing Ant Design presentational components
- Testing components with callbacks and conditional rendering
- Need to validate prop combinations and edge cases

Common Pitfalls (Learned):

1. **Locale Formatting (German):**
   - de-DE uses `.` for thousands separator: `9999.99 → 9.999,99`
   - Test regex: `/9\.999,99/` (escape the dot)
   - ✗ Wrong: `/9999,99/` (will fail on large numbers)
   - ✓ Right: `/9\.999,99/` or flexible matcher

2. **Ant Design Class Names:**
   - Loading state: `ant-btn-loading` (not `ant-button-loading`)
   - Check: `expect(button).toHaveClass('ant-btn-loading')`
   - Find classes in actual render output, don't guess

3. **Text Split Across Elements:**
   - Ant Design wraps text in `<Text>` or `<span>` components
   - Text matcher won't find split text: `"9.999" + "€"` separate
   - ✗ Wrong: `screen.getByText(/9.999,99 €/)`
   - ✓ Right: Use container.querySelector or flexible matchers

4. **Popconfirm (Confirmation Dialogs):**
   - Click action → opens modal
   - Then find and click OK/Cancel button
   - Use `screen.findByRole('button', { name: /ja/i })`

Process:

1. **Test all prop combinations:**
   - With/without each optional prop
   - Null vs undefined vs empty string
   - Different data types (numbers, strings, arrays)

2. **Callback validation:**
   - Mock callbacks with `vi.fn()`
   - Verify callbacks called with correct arguments
   - Test callback NOT called in negative cases

3. **Conditional rendering:**
   - Empty state (no data) → shows fallback
   - With data → shows content
   - Loading state → displays indicator
   - Edge cases (single item, many items)

4. **Avoid brittle tests:**
   - Don't rely on exact CSS classes (use `getByRole` instead)
   - Don't test Ant Design internals
   - Test user interactions, not implementation

Example (FormActionButtons):

```typescript
it('shows update label when isEditing is true', () => {
  render(<FormActionButtons onCancel={vi.fn()} isEditing={true} />);
  expect(screen.getByRole('button', { name: /aktualisieren/i })).toBeInTheDocument();
});

it('calls onCancel when cancel button clicked', async () => {
  const handleCancel = vi.fn();
  render(<FormActionButtons onCancel={handleCancel} />);
  await userEvent.click(screen.getByRole('button', { name: /abbrechen/i }));
  expect(handleCancel).toHaveBeenCalledOnce();
});
```

Output:

- Comprehensive unit tests (not just happy path)
- ≥80% code coverage
- Tests that survive refactoring (not brittle)
- Clear test names that document expected behavior
