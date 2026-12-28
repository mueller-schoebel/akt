# TypeScript Type Safety in Tests

**TL;DR:** Replace type suppressions with proper concrete typing. Mock responses must wrap actual data in `ApiResponse<T>`. Error objects use `Object.assign()`, not casting.

---

## The Problem

When writing Vitest tests with TypeScript, types often feel "in the way." Developers resort to:

1. **File-level suppressions** — `/* eslint-disable @typescript-eslint/no-explicit-any */`
2. **Broad casts** — `(error as unknown).response = { status: 404 }`
3. **Missing wrappers** — `mockResolvedValue(userData)` instead of `ApiResponse<UserData>`
4. **Flexible-but-unsafe** — Bare `{}` or `{} as unknown` for all mock responses

This masks real type mismatches and makes tests harder to maintain.

---

## Root Cause: API Response Contract Mismatch

Production services return wrapped responses:

```typescript
// In yearMetadataService.ts (production)
async getMetadata(year: number): Promise<ApiResponse<YearMetadata>> {
  const response = await apiService.get(`/api/years/${year}/metadata`);
  return response;  // ← Returns ApiResponse<T>
}
```

But tests were mocking bare responses:

```typescript
// WRONG: Bare object, not wrapped
vi.mocked(apiService.get).mockResolvedValue(userData) // Type mismatch!

// Service expects: ApiResponse<YearMetadata>
// Mock returns: YearMetadata
```

**Result:** TypeScript error:

> "Argument of type 'YearMetadata' is not assignable to parameter of type 'ApiResponse<unknown>'"

---

## Solution 1: Wrap Mock Responses in ApiResponse<T>

Every API mock must match the production return type.

### Pattern

```typescript
import type { ApiResponse, YearMetadata } from '@/types'

// Define expected data
const expectedMetadata: YearMetadata = {
  id: 1,
  year: 2025,
  highest_ticket_number: 5000,
  max_double_winners: 3,
  max_triple_winners: 1,
  created_at: '2025-01-01T00:00:00Z',
  updated_at: '2025-01-01T00:00:00Z',
}

// Wrap in ApiResponse<T> structure
vi.mocked(apiService.get).mockResolvedValue({
  data: expectedMetadata,
  success: true,
  message: 'Retrieved',
  timestamp: new Date().toISOString(),
})
```

### For Delete Operations (null data)

```typescript
const deleteResponse: ApiResponse<null> = {
  data: null,
  message: 'Deleted',
  success: true,
  timestamp: new Date().toISOString(),
}

vi.mocked(apiService.delete).mockResolvedValue(deleteResponse)
```

---

## Solution 2: Use Object.assign() for Error Objects

Don't cast error objects with `as unknown`. Use `Object.assign()` instead.

### ❌ Wrong

```typescript
const error = new Error('Not Found')
;(error as unknown).response = { status: 404 } // Type suppression!
```

### ✅ Correct

```typescript
const error = new Error('Not Found')
Object.assign(error, { response: { status: 404 } })
```

### For Complex Error Structures

```typescript
const error = new Error('Validation failed')
Object.assign(error, {
  response: {
    status: 400,
    data: {
      message: 'Input payload validation failed',
      fields: { highest_ticket_number: 'Must be >= 0' },
    },
  },
})

vi.mocked(apiService.post).mockRejectedValue(error)
```

---

## Solution 3: Type Services Return Values

When unsure what a service returns, check the type definition:

```typescript
// In yearMetadataService.ts
async updateMetadata(year: number, data: YearMetadataFormData): Promise<YearMetadata> {
  // ↑ Returns: YearMetadata (not ApiResponse!)
  // But apiService.put() returns ApiResponse<YearMetadata>
  // So the service must unwrap it internally
}
```

**Thus in tests:**

- If service returns `Promise<T>` → mock `T`
- If service returns `Promise<ApiResponse<T>>` → mock entire `ApiResponse<T>`
- Check the `.ts` file signature, not the implementation

---

## Common Pitfalls

**Empty mocks:** ❌ `mockResolvedValue({})` → ✅ Always wrap: `{ data: {}, success: true, message: '...', timestamp: ... }`

**Bare responses:** ❌ `mockResolvedValue(userData)` → ✅ Wrap all: `{ data: userData, success: true, ... }`

**Inconsistent wrapping:** ❌ Some tests bare, some wrapped → ✅ All wrapped consistently across test file

---

## Quick Conversion Checklist

1. Import types: `import type { ApiResponse, YourDataType } from '@/types';`
2. Find bare mocks: `mockResolvedValue(userData)`, `mockResolvedValue({})`
3. Wrap each: `{ data: expectedData, success: true, message: '...', timestamp: ... }`
4. Fix errors: Use `Object.assign(error, { property: value })` instead of casting
5. Remove suppressions: Delete file-level `/* eslint-disable @typescript-eslint/no-explicit-any */`
6. Verify: Run `npm run test:unit` — all tests pass with proper types

---

## References

- **Types:** `src/types/index.ts` — `ApiResponse<T>` definition
- **Example:** `src/tests/yearMetadataRequirements.test.ts` — wrapped mock patterns
- **Guide:** [Testing Best Practices](../../../guides/testing/fundamentals/testing-best-practices.md)
