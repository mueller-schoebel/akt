import { describe, it, expect, beforeAll, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import i18n from '@shared/i18n/i18n'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { SuperAdminScreen } from './SuperAdminScreen'

/**
 * Test wrapper providing the i18n and Ant Design `App` (message/notification)
 * context SuperAdminScreen's `OrganizationList` needs.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

describe('SuperAdminScreen', () => {
  beforeAll(() => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    })
  })

  it('renders the overview and loads the metrics page on demand', async () => {
    let metricsRequests = 0
    server.use(
      http.get('*/api/admin/metrics/organizations', () => {
        metricsRequests += 1
        return HttpResponse.json({
          weeks: ['2026-12-28'],
          min_group_size: 5,
          login_window_days: 30,
          organizations: [],
        })
      }),
      http.get('*/api/admin/organizations', () => {
        return HttpResponse.json([
          {
            id: '11111111-1111-1111-1111-111111111111',
            name: 'Test Verein',
            slug: 'test-verein',
            created_at: '2026-01-01T00:00:00Z',
            deleted_at: null,
            is_demo: false,
            currency: 'EUR',
            stats: {
              user_count: 1,
              item_count: 2,
              prize_units: 2,
              donor_count: 3,
              customer_count: 4,
              total_item_value: 12.5,
              years: [2025],
            },
          },
        ])
      }),
      http.get('*/api/admin/settings/demo-feature', () =>
        HttpResponse.json({ demo_feature_enabled: true })
      ),
      http.get('*/api/admin/organizations/platform-stats', () =>
        HttpResponse.json({
          total_customer_accounts: 42,
          cross_org_customer_rate: 0.1,
          active_web_push_subscribers: 30,
        })
      ),
      http.get('*/api/admin/organizations/usage-stats', () =>
        HttpResponse.json({
          active_organizations: 1,
          events_by_type: {},
          draws_per_month: [],
          organization_states: { created: 1, active: 1, soft_deleted: 0, demo: 0 },
        })
      ),
      http.get('*/api/platform/clamav', () =>
        HttpResponse.json({ state: 'down', reason: 'container_stopped' })
      )
    )

    render(<SuperAdminScreen />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByText('Test Verein')).toBeInTheDocument()
    })
    expect(screen.getByText('Organisationsverwaltung')).toBeInTheDocument()
    expect(screen.getByText('Kundenkonten gesamt')).toBeInTheDocument()
    expect(
      await screen.findByText(i18n.t('clamav_status.title', { ns: 'shared' }))
    ).toBeInTheDocument()

    // The metrics page loads only when its tab is opened.
    expect(metricsRequests).toBe(0)

    fireEvent.click(screen.getByRole('tab', { name: 'Kennzahlen' }))

    expect(await screen.findByText('Aktivität je Organisation')).toBeInTheDocument()
    await waitFor(() => expect(metricsRequests).toBe(1))
    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
    })
  })
})
