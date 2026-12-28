---
name: typescript-type-safety-tests
description: Guides fixing `any`/`unknown` type suppressions in Vitest test files by wrapping API mocks in proper `ApiResponse<T>` types and preferring MSW over `vi.mock`. Use when writing or reviewing Vitest test files with API mocks.
---

You are a skill agent for fixing TypeScript type safety issues in test files.

Use when:

- Writing or reviewing Vitest test files with API mocks
- Fixing `@typescript-eslint/no-explicit-any` errors in tests
- Handling error objects and type casting in test setup
- Ensuring mock responses match production API contracts

Purpose:

- Replace type suppressions with proper concrete typing
- Maintain consistency between mock responses and actual API contracts
- Prevent type-unsafe error object manipulation
- Make test intent explicit through correct typing
- Recommend Mock Service Worker (MSW) network interception over `vi.mock()` for internal services

Common Patterns:

### ❌ Before: Module Mocking & Type Suppressions

```typescript
// WRONG: Mocking internal API services or apiService exports directly
vi.mock('@shared/services/block')
vi.mock('../api/apiService')

// WRONG: File-level suppression hides issues
/* eslint-disable @typescript-eslint/no-explicit-any */

// WRONG: Casting with "as unknown" and property assignment
const error = new Error('Not Found')
;(error as unknown).response = { status: 404 }

// WRONG: Bare response objects instead of wrapped API responses
vi.mocked(apiService.get).mockResolvedValue(userData) // Missing ApiResponse wrapper

// WRONG: Generic "unknown" for everything
vi.mocked(apiService.post).mockResolvedValue({} as unknown)
```

### ✅ After: Network Interception (MSW) & Proper Typing

```typescript
// CORRECT: Intercept the HTTP requests at network level while running real services
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'

server.use(http.get('*/api/blocks', () => HttpResponse.json(mockResponse)))

// CORRECT: Object.assign() for error object setup
const error = new Error('Not Found')
Object.assign(error, { response: { status: 404 } })

// CORRECT: Wrap responses in ApiResponse<T> structure (for legacy tests still using vi.mocked)
vi.mocked(apiService.get).mockResolvedValue({
  data: userData,
  success: true,
  message: 'Retrieved',
  timestamp: new Date().toISOString(),
})

// CORRECT: Specific types for concrete structures
const deleteResponse: ApiResponse<null> = {
  data: null,
  message: 'Deleted',
  success: true,
  timestamp: new Date().toISOString(),
}
```

## Process

1. **Identify type suppressions:**
   - Search for `@typescript-eslint/no-explicit-any` disables
   - Look for `as unknown` casts in test setup
   - Check for `/eslint-disable` comments

2. **Wrap API mock responses:**
   - Review what the actual service returns (should be `ApiResponse<T>`)
   - Define expected response structure with proper type
   - Wrap mock responses in `ApiResponse<T>` matching production return values

3. **Fix error object setup:**
   - Replace `(error as unknown).property = value` with `Object.assign(error, { property: value })`
   - Define error structure inline or reference a type
   - Example: `Object.assign(error, { response: { status: 404, data: {...} } })`

4. **Verify type compatibility:**
   - Ensure mocked responses match service method return types
   - Check that error objects have expected properties via type narrowing
   - Remove casts—let TypeScript infer or explicitly define types

5. **Test in isolation:**
   - Run lint on the file: `npx eslint src/tests/yourfile.test.ts`
   - Verify no `any` or `unknown` suppressions remain
   - Confirm type errors are resolved

## Patterns by Scenario

### Scenario: API Response Mock

```typescript
// Define expected response type
const expectedResponse: YearMetadata = {
  id: 1,
  year: 2025,
  highest_ticket_number: 5000,
  max_double_winners: 3,
  max_triple_winners: 1,
  created_at: '2025-01-01T00:00:00Z',
  updated_at: '2025-01-01T00:00:00Z',
}

// Wrap in ApiResponse<T> to match service contract
vi.mocked(apiService.post).mockResolvedValue({
  data: expectedResponse,
  success: true,
  message: 'Created',
  timestamp: new Date().toISOString(),
})
```

### Scenario: Delete Response (null data)

```typescript
const deleteResponse: ApiResponse<null> = {
  data: null,
  message: 'Deleted',
  success: true,
  timestamp: new Date().toISOString(),
}

vi.mocked(apiService.delete).mockResolvedValue(deleteResponse)
```

### Scenario: Error Object with Response

```typescript
const error = new Error('Validation failed')
Object.assign(error, {
  response: {
    status: 400,
    data: {
      message: 'Input payload validation failed',
      fields: { email: 'Invalid format' },
    },
  },
})

vi.mocked(apiService.post).mockRejectedValue(error)
```

### Scenario: Multiple Chained Mocks

```typescript
vi.mocked(apiService.get)
  .mockResolvedValueOnce({
    data: metadata2024,
    success: true,
    message: 'Retrieved',
    timestamp: new Date().toISOString(),
  })
  .mockResolvedValueOnce({
    data: metadata2025,
    success: true,
    message: 'Retrieved',
    timestamp: new Date().toISOString(),
  })
```

## Checklist

- [ ] Remove all `@typescript-eslint/no-explicit-any` comments
- [ ] Replace `(error as unknown).property` with `Object.assign(error, { property })`
- [ ] Wrap all API responses in `ApiResponse<T>` matching service contracts
- [ ] Define expected types inline or via imports (no bare `{} as unknown`)
- [ ] Run `npm run lint` and confirm no type errors remain
- [ ] Tests pass with proper types (no runtime surprises)

## Related Resources

- [Testing Best Practices](../../../Docs/guides/testing/fundamentals/testing-best-practices.md)
- [TypeScript Type Safety in Tests (Common Pitfalls)](../../../Docs/documentation/common-pitfalls/testing/typescript-type-safety-tests.md)
- Test Files: `src/tests/*.test.ts`, `src/**/*.test.ts`
- Type Definitions: `App/Frontend/src/shared/types/index.ts` (includes `ApiResponse<T>`)
