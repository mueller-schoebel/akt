import { http, HttpResponse } from 'msw'

/**
 * Default MSW request handlers for CustomerPWA tests.
 *
 * Kept as close to empty as possible — individual tests register the
 * handlers they need via `server.use(...)`. The one exception is the
 * organization lookup: `AppHeader` renders on every org-scoped route and
 * fetches it purely for display, so without a default every unrelated
 * screen test would fail on `onUnhandledRequest: 'error'` for a request
 * that has nothing to do with what it is testing.
 */
export const handlers = [
  http.get('*/api/public/customer-portal/organization/:orgSlug', ({ params }) =>
    HttpResponse.json({ name: 'Test Organisation', slug: params.orgSlug })
  ),
]
