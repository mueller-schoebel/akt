# Extract Atomic Dumb Components

**TL;DR:** Extract inline render logic into small, single-responsibility, fully-typed components. Target: >50 lines of render code, duplicated patterns, or nested conditionals. Result: reusable, testable components with ≥80% coverage.

---

## When to Extract

Extract when: **Render logic >50 lines**, **duplicated patterns**, **nested conditionals**, or **test coverage hard**.

**Don't extract if:** <30 lines and used only once, or requires heavy prop drilling (>4 levels).

---

## Extraction Process (5 Steps)

### 1. Identify the Candidate

Scan for patterns in table column renderers, form buttons, or conditional sections:

```typescript
// ❌ Before: Inline render logic (duplicated in 3 forms)
<Form.Item style={{ marginBottom: 0 }}>
  <Space style={{ width: '100%', justifyContent: 'flex-end' }}>
    <Button onClick={onCancel}>Abbrechen</Button>
    <Button type="primary" htmlType="submit">
      {isEditing ? 'Aktualisieren' : 'Erstellen'}
    </Button>
  </Space>
</Form.Item>
```

### 2. Create Component with Props Only

**File structure:**

```text
src/shared/components/FormActionButtons/
├── FormActionButtons.tsx
├── FormActionButtons.test.tsx
└── index.ts
```

**Component (TypeScript required):**

```typescript
export interface FormActionButtonsProps {
  onCancel: () => void;
  isLoading?: boolean;
  isEditing?: boolean;
  createLabel?: string;
  updateLabel?: string;
  cancelLabel?: string;
  showIcon?: boolean;
}

export function FormActionButtons({
  onCancel,
  isLoading = false,
  isEditing = false,
  createLabel = 'Erstellen',
  updateLabel = 'Aktualisieren',
  cancelLabel = 'Abbrechen',
  showIcon = false,
}: FormActionButtonsProps) {
  return (
    <Space>
      <Button type="primary" htmlType="submit" loading={isLoading}>
        {isEditing ? updateLabel : createLabel}
      </Button>
      <Button onClick={onCancel}>{cancelLabel}</Button>
    </Space>
  );
}
```

**Key rules:**

- ✅ Accept all state as **props only**
- ✅ No hooks (except `ReactNode` for children)
- ✅ No services, context, or business logic
- ✅ Interface exported for consumers
- ❌ No `any` types

### 3. Create Barrel Export

**Component `index.ts`:**

```typescript
export { FormActionButtons } from './FormActionButtons'
export type { FormActionButtonsProps } from './FormActionButtons'
```

**Parent `components/index.ts`:**

```typescript
export { FormActionButtons } from './FormActionButtons'
export { OtherComponent } from './OtherComponent'
// Re-export all extracted components
```

### 4. Update Consumers

**Before:**

```typescript
import { Button, Space } from 'antd';

function CustomerForm() {
  return (
    <Form.Item style={{ marginBottom: 0 }}>
      <Space>
        <Button onClick={onCancel}>Abbrechen</Button>
        <Button type="primary" htmlType="submit">
          {isEditing ? 'Aktualisieren' : 'Erstellen'}
        </Button>
      </Space>
    </Form.Item>
  );
}
```

**After:**

```typescript
import { FormActionButtons } from '@shared/components/FormActionButtons';

function CustomerForm() {
  return (
    <Form.Item style={{ marginBottom: 0 }}>
      <FormActionButtons onCancel={onCancel} isEditing={isEditing} />
    </Form.Item>
  );
}
```

### 5. Write Unit Tests (≥80% coverage)

```typescript
describe('FormActionButtons', () => {
  it('renders submit and cancel buttons', () => {
    render(<FormActionButtons onCancel={vi.fn()} />);
    expect(screen.getByRole('button', { name: /erstellen/i })).toBeInTheDocument();
  });

  it('shows update label when isEditing is true', () => {
    render(<FormActionButtons onCancel={vi.fn()} isEditing={true} />);
    expect(screen.getByRole('button', { name: /aktualisieren/i })).toBeInTheDocument();
  });

  it('calls onCancel when cancel button clicked', async () => {
    const handleCancel = vi.fn();
    const user = userEvent.setup();
    render(<FormActionButtons onCancel={handleCancel} />);
    await user.click(screen.getByRole('button', { name: /abbrechen/i }));
    expect(handleCancel).toHaveBeenCalledOnce();
  });
});
```

## Real World Results (Phase 1)

Identified 4 candidates across forms/lists: **FormActionButtons**, **ContactRenderer**, **PricesRenderer**, **BlocksRenderer**. Result: 8 reusable components, ~160 lines removed, 43 tests (all passing), consistent behavior.

---

## Checklist

- [ ] Component accepts **only props** (no hooks, services, context)
- [ ] Interface exported and well-typed (no `any`)
- [ ] Barrel exports created (`index.ts` in component folder and parent)
- [ ] All consumers updated to import from new component
- [ ] Unit tests written (≥80% coverage)
- [ ] Tests pass locally: `npm test -- ComponentName`
- [ ] No prop drilling (props passed directly, not nested)
- [ ] Component <150 lines (if >150, split further)

---

## Related Guides

- [Extract Component to Screen](./extract-component-to-screen.md) — Moving features to dedicated screens
- [Frontend Folder Structure](../architecture/folder-structure.md) — Component organization patterns
- [Testing Dumb Components](../../testing/component-testing/testing-dumb-components.md) — Testing presentational components
