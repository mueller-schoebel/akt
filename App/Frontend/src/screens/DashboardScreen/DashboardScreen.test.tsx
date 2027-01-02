import { beforeEach, describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import i18n from '@shared/i18n/i18n'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { StaticAuthProvider } from '@/tests/staticAuth'
import { DashboardScreen } from './DashboardScreen'

vi.mock('@shared/context', () => ({
  useYear: () => ({ currentYear: 2026, setYear: vi.fn(), isLoading: false }),
}))

/**
 * Test wrapper providing the i18n and Ant Design `App` context DashboardScreen needs.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <StaticAuthProvider>
        <App>{children}</App>
      </StaticAuthProvider>
    </I18nextProvider>
  )
}

/**
 * Wait budget for every async assertion in this file. The dashboard loads in a
 * waterfall (stats, then the KPI row's progress, then the delivery-by-day chart)
 * after a cold render, which takes about 1-2 s under CI load. The 1 s waitFor
 * default flaked there, so each wait gets 5 s instead.
 */
const LOAD_TIMEOUT = { timeout: 5000 }

describe('DashboardScreen', () => {
  beforeEach(() => {
    server.use(
      http.get('*/api/dashboard/progress', () => {
        return HttpResponse.json({
          year: 2026,
          item_count: 8,
          unit_count: 10,
          total_value: 120,
          has_draw: true,
          drawn_units: 9,
          unassigned_units: 1,
          delivered_units: 3,
          delivery_rate: 3 / 9,
        })
      }),
      http.get('*/api/dashboard/delivery-by-day', () => {
        return HttpResponse.json({
          year: 2026,
          has_draw: false,
          days: [],
          unassigned_units: 0,
        })
      })
    )
  })

  it('renders the KPI row above the charts', async () => {
    server.use(
      http.get('*/api/dashboard/stats', () => {
        return HttpResponse.json({
          registration_breakdown: { pwa: 0, paper: 0 },
          fulfillment_breakdown: {},
          delivery_method_breakdown: {},
        })
      })
    )

    render(<DashboardScreen />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByText('Auslieferungsquote')).toBeInTheDocument()
    }, LOAD_TIMEOUT)
    expect(screen.getByText('3 von 9 Stück mit Gewinner ausgeliefert')).toBeInTheDocument()
    expect(
      await screen.findByText('Für 2026 gibt es noch keine Auslosung.', {}, LOAD_TIMEOUT)
    ).toBeInTheDocument()
  })

  it('renders the breakdown chart cards with fetched data', async () => {
    server.use(
      http.get('*/api/dashboard/stats', () => {
        return HttpResponse.json({
          registration_breakdown: { pwa: 5, paper: 3 },
          fulfillment_breakdown: { offen: 2, verteilt: 4, problem: 1 },
          delivery_method_breakdown: { Versand: 5, Abholung: 2 },
        })
      })
    )

    render(<DashboardScreen />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByText('Kundenregistrierungen')).toBeInTheDocument()
    }, LOAD_TIMEOUT)
    expect(screen.getByText('Erfüllungsstatus')).toBeInTheDocument()
    expect(screen.getByText('Versandarten')).toBeInTheDocument()
    expect(screen.getByText(/unabhängig vom gewählten Jahr/)).toBeInTheDocument()
  })

  it('shows an error message when the request fails', async () => {
    server.use(
      http.get('*/api/dashboard/stats', () => {
        return HttpResponse.json({ error_code: 'auth.admin_required' }, { status: 403 })
      })
    )

    render(<DashboardScreen />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument()
    }, LOAD_TIMEOUT)
  })

  it('shows an empty state for a breakdown with no data', async () => {
    server.use(
      http.get('*/api/dashboard/stats', () => {
        return HttpResponse.json({
          registration_breakdown: { pwa: 0, paper: 0 },
          fulfillment_breakdown: {},
          delivery_method_breakdown: {},
        })
      })
    )

    render(<DashboardScreen />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getAllByText('Noch keine Daten').length).toBeGreaterThan(0)
    }, LOAD_TIMEOUT)
  })
})
