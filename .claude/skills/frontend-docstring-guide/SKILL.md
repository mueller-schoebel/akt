---
name: frontend-docstring-guide
description: Reference for JSDoc documentation conventions on React components, hooks, services, and types, enforced by eslint-plugin-jsdoc. Use when writing or reviewing new frontend TypeScript code in App/Frontend/src/.
---

# Frontend TypeScript/JSDoc Guide

Use when:

- Writing new React components in `src/`
- Adding services, utilities, or hooks
- Exporting functions, types, or interfaces from modules
- Creating reusable presentational or container components

Format: JSDoc comments for TypeScript (readable in IDE tooltips)

---

## Component Docstrings

**Required for:** All exported React components

**Format:**

````typescript
/**
 * Brief one-liner describing the component's purpose.
 *
 * Longer description explaining what the component renders,
 * when to use it, and any constraints or side effects.
 *
 * @param props - Component props object
 * @returns React element
 *
 * @example
 * ```tsx
 * <MyComponent onSuccess={handleSuccess} isLoading={false} />
 * ```
 */
export function MyComponent({ onSuccess, isLoading }: MyComponentProps) {
    return <div>Component content</div>;
}
````

**Example from project:**

````typescript
/**
 * Donator Form Component
 *
 * Form for creating and editing donators in the system.
 * Displays text input for name/contact, submit/cancel buttons.
 * Handles form validation and submission to API.
 *
 * @param donator - Existing donator object (for editing) or undefined (for creation)
 * @param onSuccess - Callback fired when form successfully submitted
 * @param onCancel - Callback fired when user clicks cancel button
 * @returns React element
 *
 * @example
 * ```tsx
 * <DonatorForm onSuccess={() => refetch()} onCancel={() => setOpen(false)} />
 * ```
 */
export function DonatorForm({ donator, onSuccess, onCancel }: DonatorFormProps) {
  // Component implementation
}
````

---

## Function/Service Docstrings

**Required for:** All exported functions and service methods

**Format:**

````typescript
/**
 * Brief description of what the function does.
 *
 * Longer description with context, side effects, or important behavior.
 *
 * @param param1 - Description of param1
 * @param param2 - Description of param2 (optional, defaults to X)
 * @returns Description of return value
 *
 * @throws {ErrorType} Condition when error is thrown
 *
 * @example
 * ```tsx
 * const user = await fetchUser(123);
 * ```
 */
export async function fetchUser(id: number): Promise<User> {
  // Implementation
}
````

**Example from project (Service):**

````typescript
/**
 * Donator API Service
 *
 * Handles all donator-related API calls with error handling and type safety.
 */

/**
 * Get all donators with pagination and search support.
 *
 * @param page - Page number (1-based), defaults to 1
 * @param search - Optional search term for filtering by name
 * @returns Array of donator objects with pagination metadata
 *
 * @example
 * ```typescript
 * const donators = await donatorService.getAllDonators(1, "john");
 * ```
 */
getAllDonators: async (page: number = 1, search?: string): Promise<DonatorResponse[]> => {
  // Implementation
}
````

---

## Type/Interface Docstrings

**Required for:** All exported types and interfaces

**Format:**

```typescript
/**
 * Brief description of what this type represents.
 *
 * @typedef {Object} MyType
 * @property {Type} property1 - Description of property1
 * @property {Type} property2 - Description of property2
 */
interface MyType {
  property1: string
  property2: number
}
```

**Example from project:**

```typescript
/**
 * Props for the DonatorForm component.
 *
 * Defines the input props accepted by DonatorForm.
 * At least one of `donator` or `onSuccess` should be provided.
 */
interface DonatorFormProps {
  /**
   * Existing donator object for editing.
   * If undefined, form is in "create new" mode.
   */
  donator?: Donator

  /**
   * Callback fired when form successfully submitted.
   * Receives the created/updated donator object.
   */
  onSuccess: (donator: Donator) => void

  /**
   * Callback fired when user clicks cancel button.
   */
  onCancel: () => void
}
```

**Inline property documentation (alternative for simple interfaces):**

```typescript
interface AuthFormContainerProps {
  /** The main heading/title of the form */
  title: string
  /** Optional callback when user clicks "switch to register" link */
  onSwitchToRegister?: () => void
  /** Whether form is currently processing submission */
  isLoading?: boolean
}
```

---

## Hook Docstrings

**Required for:** All exported custom hooks

**Format:**

````typescript
/**
 * Brief description of what the hook does.
 *
 * Longer description explaining the hook's purpose, when to use it,
 * and any side effects or dependencies.
 *
 * @param param - Description of parameter
 * @returns Object with {state, actions} or return value description
 *
 * @example
 * ```typescript
 * const { data, loading, error } = useFetchCustomers();
 * ```
 */
export function useMyHook(param?: string): MyHookReturn {
  // Hook implementation
}
````

---

## Common Patterns in AdventskalenderTombola

### Presentational Components

```typescript
/**
 * Customer List Table Component
 *
 * Displays a table of customers with pagination and filtering.
 * Presentational component (data fetching handled by container).
 *
 * @param customers - Array of customer objects to display
 * @param onEdit - Callback when user clicks edit action
 * @param onDelete - Callback when user clicks delete action
 * @param isLoading - Whether data is currently loading
 * @returns React element
 */
export function CustomerListTable({
  customers,
  onEdit,
  onDelete,
  isLoading,
}: CustomerListTableProps) {
  // Implementation
}
```

### Container/Smart Components

````typescript
/**
 * Customer Management Page Container
 *
 * Fetches customer data, handles state management, and coordinates
 * interactions between CustomerListTable and CustomerForm components.
 * Manages API calls and loading states.
 *
 * @returns React element
 *
 * @example
 * ```tsx
 * <CustomerManagementContainer />
 * ```
 */
export function CustomerManagementContainer() {
  // Container implementation with hooks
}
````

### Service/Utility Functions

````typescript
/**
 * Safely cast API response to expected type.
 *
 * Reduces code duplication and centralizes type assertion logic
 * for API response handling.
 *
 * @param response - Raw API response object
 * @returns Typed response object
 *
 * @throws {TypeError} If response doesn't match expected structure
 *
 * @example
 * ```typescript
 * const prizes = castResponse<Prize[]>(apiResponse);
 * ```
 */
const castResponse = <T>(response: unknown): T => {
  if (!response || typeof response !== 'object') {
    throw new TypeError('Invalid response')
  }
  return response as T
}
````

### Custom Hooks

````typescript
/**
 * Hook for managing form state and validation.
 *
 * Provides form value state, error handling, and submission logic.
 * Simplifies form component implementation for reusability.
 *
 * @param initialValues - Initial form values
 * @param onSubmit - Callback when form is submitted
 * @returns Object with {values, errors, setFieldValue, handleSubmit, isLoading}
 *
 * @example
 * ```typescript
 * const { values, errors, handleSubmit } = useForm(
 *     { name: "", email: "" },
 *     async (values) => await submitForm(values),
 * );
 * ```
 */
export function useForm<T extends Record<string, unknown>>(
  initialValues: T,
  onSubmit: (values: T) => Promise<void>
): UseFormReturn<T> {
  // Hook implementation
}
````

---

## Type Safety Best Practices

### Generic Components

````typescript
/**
 * Generic Table Component
 *
 * Reusable table component that works with any data type.
 * Provides column rendering, sorting, and pagination.
 *
 * @template T - The type of data displayed in the table
 *
 * @param data - Array of items to display
 * @param columns - Column configuration array
 * @param onRowClick - Callback when user clicks a row
 * @returns React element
 *
 * @example
 * ```typescript
 * <GenericTable<Customer>
 *     data={customers}
 *     columns={[{ key: "name", label: "Name" }]}
 *     onRowClick={(customer) => console.log(customer.id)}
 * />
 * ```
 */
export function GenericTable<T extends Record<string, unknown>>({
  data,
  columns,
  onRowClick,
}: GenericTableProps<T>) {
  // Implementation
}
````

### Union Types in APIs

````typescript
/**
 * Fetch customers or prizes depending on resource type.
 *
 * @param resourceType - Which resource to fetch
 * @returns Promise resolving to either customers or prizes array
 *
 * @example
 * ```typescript
 * const customers = await fetchResource("customers");
 * const prizes = await fetchResource("prizes");
 * ```
 */
export async function fetchResource(
  resourceType: 'customers' | 'prizes'
): Promise<Customer[] | Prize[]> {
  // Implementation
}
````

---

## Private vs. Public

**Public (document fully):**

- Exported functions, components, hooks
- Public service methods
- Exported types and interfaces
- Re-exported utilities from other modules

**Private (minimal/no documentation):**

- Helper functions with `_` prefix
- Internal component sub-components
- Local utility functions within a file
- Inline callbacks in component state

**Example:**

```typescript
/**
 * Public API for fetching customers.
 *
 * @param year - The year to filter customers for
 * @returns Array of customers
 */
export async function getCustomers(year: number): Promise<Customer[]> {
  return _fetchWithRetry(`/api/customers?year=${year}`)
}

// Private helper - minimal/no documentation needed
async function _fetchWithRetry(url: string, retries = 3): Promise<unknown> {
  try {
    return await fetch(url)
  } catch (e) {
    if (retries > 0) return _fetchWithRetry(url, retries - 1)
    throw e
  }
}
```

---

## Enforcement via CI/CD

- **Tool:** `eslint-plugin-jsdoc` with strict rules
- **Command:** `npm run lint`
- **Config:** `App/Frontend/eslint.config.js`

**Local validation:**

```bash
# Check JSDoc on exports
npm run lint

# Generate type documentation (reference)
npm run docs
```

**CI workflow:**

- Runs on every PR targeting `main` or `dev`
- Fails PR if exported functions/components missing JSDoc
- Fails PR if @param/@returns missing on public APIs

---

## Common Pitfalls (Learned)

1. **Missing @param annotations:**
   - Every parameter should have a JSDoc `@param` entry
   - ✗ Wrong: No @param documentation
   - ✓ Right: `@param name - The user's full name`

2. **Generic types not documented:**
   - If using `<T>`, document with `@template T`
   - Helps IDE users understand expected types

3. **No @returns on async functions:**
   - Document what Promise resolves to, not the Promise itself
   - ✗ Wrong: `@returns Promise<void>`
   - ✓ Right: `@returns Promise resolving to updated user object`

4. **Callback documentation:**
   - Document callback type and when it fires
   - Include which arguments are passed to callback

5. **Interface properties without descriptions:**
   - Use inline `/** description */` on every property
   - Improves IDE tooltips for users of the component

---

## Review Checklist

When reviewing code:

- [ ] All exported components have top-level JSDoc
- [ ] @param documented for all function parameters
- [ ] @returns documented with specific type info
- [ ] Interfaces/types have property-level documentation
- [ ] Custom hooks documented with usage example
- [ ] No bare `any` types (should be `unknown` or specific type)
- [ ] Callback parameters documented with callback signature
- [ ] Examples included for complex components/hooks
