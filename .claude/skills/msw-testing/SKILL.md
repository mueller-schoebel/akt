---
name: msw-testing
description: Explains how to intercept API calls at the network level with Mock Service Worker instead of mocking service modules directly, keeping frontend tests closer to production behavior. Use when writing tests for components, hooks, or services that call the API.
---

# Skill: Network-Level Interception with MSW

**When to use:** Testing API-connected frontend components, custom hooks, or services without mocking raw JavaScript imports or fetch modules.

**Status:** Documented from Testing Setup Improvements (July 2026)

## Problem

Mocking JavaScript imports (e.g. `vi.mock('@shared/services/block')` or `vi.mock('../api/apiService')`) causes several issues:

1. **Hoisting & Scope:** `vi.mock` is hoisted to the top, making dynamic changes across tests complex and verbose.
2. **Refactoring Safety:** Tests pass even if service return types or API shapes change, leading to silent production failures.
3. **Reduced Test Depth:** It bypasses serialization, path building, and client configurations, reducing test coverage.

## Solution Pattern

Intercept API calls on the network level using **Mock Service Worker (MSW)**. The application code runs exactly as it would in production, making real network requests that are caught and stubbed by MSW.

### 1. Global Setup (already configured)

The MSW lifecycle is managed globally in [setup.ts](../../../App/Frontend/src/tests/setup.ts):

- `server.listen()` boots MSW before tests.
- `server.resetHandlers()` clears runtime overrides after each test.
- `server.close()` stops MSW after all tests.

MSW 3 intercepts at socket level, so jsdom behaves as it would against a real server:

- The Frontend test page runs on the API origin (`TEST_API_ORIGIN` in `vite.config.ts`). Build test URLs from `window.location.origin`; another origin triggers a CORS preflight that no handler matches.
- Responses take several ticks. Wait for the state you assert or click on (`findByRole`, `toBeEnabled()`), not for something that renders before the data arrives.

### 2. Mocking HTTP Requests inside Tests

Use `server.use` inside `describe` or `it` blocks to declare temporary request handlers for the test case:

```typescript
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import blockService from './blockService'

describe('blockService', () => {
  it('fetches all blocks', async () => {
    const mockResponse = { blocks: [{ id: 1, name: 'Test Block' }] }

    // Intercept the GET call to /api/blocks
    server.use(
      http.get('*/api/blocks', () => {
        return HttpResponse.json(mockResponse)
      })
    )

    const result = await blockService.getAllBlocks()
    expect(result).toEqual(mockResponse)
  })
})
```

### 3. Asserting on Request Payload and URL

To verify what data the component or service sent to the API, capture it inside the MSW handler:

```typescript
it('creates a new block', async () => {
  const blockData = { name: 'New Block' }
  let capturedBody = null
  let capturedUrl = ''

  server.use(
    http.post('*/api/blocks', async ({ request }) => {
      capturedUrl = request.url
      capturedBody = await request.json()
      return HttpResponse.json({ id: 1, ...blockData })
    })
  )

  await blockService.createBlock(blockData)

  expect(capturedUrl).toContain('/api/blocks')
  expect(capturedBody).toEqual(blockData)
})
```

## Anti-patterns to avoid

❌ **Mocking the service or apiService directly** when testing components.

```typescript
// DON'T DO THIS
vi.mock('@shared/services/block')
```

_Why:_ If the service API changes, this mock does not update, hiding type errors. Use MSW instead so the component runs the real service.

❌ **Forgetting to check the request method or path** in MSW handlers.
_Why:_ `server.use(http.all(...))` can cause unintended intercepts. Always specify the exact verb (`http.get`, `http.post`, etc.) and a specific path pattern like `*/api/your-endpoint`.

❌ **Manually calling server.listen/close** inside individual test files.
_Why:_ This is globally handled in [setup.ts](../../../App/Frontend/src/tests/setup.ts). Doing it locally causes server port collisions or warnings.

## Related Documentation

- [Testing Philosophy](../../../Docs/documentation/strategy/testing/testing-philosophy.md)
- [Testing Best Practices](../../../Docs/guides/testing/fundamentals/testing-best-practices.md)
