import { http, HttpResponse } from 'msw'

export const handlers = [
  // Default retention handlers (AT-208): OrganizationSettingsScreen and the
  // Super-Admin PlatformSettingsBar load these on mount.
  http.get('*/api/organizations/me/retention', async () => {
    return HttpResponse.json({
      customer_retention_months: null,
      donor_retention_months: null,
      effective_customer_months: 36,
      effective_donor_months: 72,
      default_customer_months: 36,
      default_donor_months: 72,
      min_months: 12,
      max_months: 120,
      affected_customers: 0,
      affected_donors: 0,
      spared_customers_open_prize: 0,
    })
  }),
  http.get('*/api/organizations/me/retention/preview', async () => {
    return HttpResponse.json({
      shortened: false,
      periods: [],
      additional_customers: 0,
      additional_donors: 0,
      affected_customers: 0,
      affected_donors: 0,
      spared_customers_open_prize: 0,
    })
  }),
  http.get('*/api/admin/settings/retention-defaults/preview', async () => {
    return HttpResponse.json({
      shortened: false,
      periods: [],
      additional_customers: 0,
      additional_donors: 0,
      affected_organizations: 0,
      affected_customers: 0,
      affected_donors: 0,
      spared_customers_open_prize: 0,
      unchecked_organizations: 0,
    })
  }),
  http.get('*/api/admin/settings/retention-defaults', async () => {
    return HttpResponse.json({ customer_retention_months: 36, donor_retention_months: 72 })
  }),

  // Default login handler
  http.post('*/api/auth/login', async () => {
    return HttpResponse.json({
      access_token: 'fake-access-token',
      user: {
        id: 1,
        username: 'testuser',
        email: 'test@example.com',
        role: 'user',
      },
    })
  }),

  // Default profile handler — AuthContext refreshes the cached user in the
  // background on every mount, so this must exist even where a test never
  // asserts on it, to avoid MSW "unhandled request" warnings.
  http.get('*/api/auth/profile', async () => {
    return HttpResponse.json({
      user: {
        id: 1,
        username: 'testuser',
        email: 'test@example.com',
        role: 'user',
        is_active: true,
        created_at: '2026-01-01T00:00:00Z',
        // organization_id is required here: AuthContext's boot-time
        // background refresh (AT-166) applies whatever this handler
        // returns to the live session. Omitting it makes isSuperAdmin()
        // misclassify any org-scoped test user this default falls
        // through for, silently swapping their whole app shell mid-test.
        // Tests asserting on a specific principal should still override
        // this handler explicitly rather than rely on the default.
        organization_id: 'default-test-org-id',
        permissions: [],
      },
    })
  }),

  // Default register handler
  http.post('*/api/auth/register', async () => {
    return HttpResponse.json({ success: true })
  }),

  // Default logout handler
  http.post('*/api/auth/logout', async () => {
    return HttpResponse.json({ success: true })
  }),

  // Default token refresh handler
  http.post('*/api/auth/refresh', async () => {
    return HttpResponse.json({
      access_token: 'new-fake-access-token',
    })
  }),

  // Default demo-feature status handler — LoginForm checks this
  // unauthenticated on every mount to decide whether to show the "Demo
  // ausprobieren" button at all.
  http.get('*/api/demo/status', async () => {
    return HttpResponse.json({ enabled: true })
  }),

  // Default system capabilities handler — screens rendering DonatorLogoControl
  // fetch this to decide whether logo upload is enabled.
  http.get('*/api/system/capabilities', async () => {
    return HttpResponse.json({ logo_upload: true })
  }),

  // Default organization slug-availability handler — CreateOrganizationModal
  // checks this (debounced) while the Super Admin types a slug.
  http.get('*/api/admin/organizations/check-slug/*', async () => {
    return HttpResponse.json({ available: true })
  }),

  // Default blocks list handler
  http.get('*/api/blocks', async () => {
    return HttpResponse.json([])
  }),

  // Default customers list handler
  http.get('*/api/customers', async () => {
    return HttpResponse.json([])
  }),

  // Default items list handler
  http.get('*/api/items', async () => {
    return HttpResponse.json([])
  }),

  // Default export types handler
  http.get('*/api/exports/draws/*/types', async () => {
    return HttpResponse.json([
      { id: 'tuerchen', name: 'Türchen-Liste', filename: 'tuerchen.xlsx' },
      { id: 'shipping', name: 'Versand-Liste', filename: 'shipping.xlsx' },
    ])
  }),

  // Default zip exports handler
  http.get('*/api/exports/draws/*', async () => {
    return new HttpResponse(new Blob(['dummy content']), {
      headers: {
        'content-type': 'application/zip',
        'content-disposition': 'attachment; filename="exports.zip"',
      },
    })
  }),
]
