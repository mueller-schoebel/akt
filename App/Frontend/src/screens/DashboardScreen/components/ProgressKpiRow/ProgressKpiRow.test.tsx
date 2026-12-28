import { describe, it, expect } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import i18n from '@shared/i18n/i18n'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { StaticAuthProvider } from '@/tests/staticAuth'
import type { DashboardProgress } from '@shared/types'
import { ProgressKpiRow } from './ProgressKpiRow'

/**
 * Test wrapper providing i18n, a static admin user (currency EUR), and the antd App context.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children.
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

const baseProgress: DashboardProgress = {
  year: 2026,
  item_count: 12,
  unit_count: 20,
  total_value: 250.5,
  has_draw: true,
  drawn_units: 16,
  unassigned_units: 4,
  delivered_units: 12,
  delivery_rate: 0.75,
}

/**
 * Serves `progress` for the KPI endpoint and records the requested year.
 * @param progress - The response body.
 * @returns The list the requested `year` query values are pushed to.
 */
function serveProgress(progress: DashboardProgress) {
  const years: (string | null)[] = []
  server.use(
    http.get('*/api/dashboard/progress', ({ request }) => {
      years.push(new URL(request.url).searchParams.get('year'))
      return HttpResponse.json(progress)
    })
  )
  return years
}

describe('ProgressKpiRow', () => {
  it('renders the year KPIs with translated labels', async () => {
    const years = serveProgress(baseProgress)

    render(<ProgressKpiRow year={2026} />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByText('Auslieferungsquote')).toBeInTheDocument()
    })
    expect(years).toEqual(['2026'])
    expect(screen.getByText('Preise')).toBeInTheDocument()
    expect(screen.getByText('Stückzahl')).toBeInTheDocument()
    expect(screen.getByText('Sachwert')).toBeInTheDocument()
    expect(screen.getByText('250,50 €')).toBeInTheDocument()
    expect(screen.getByText('Ausgeloste Preise')).toBeInTheDocument()
    expect(screen.getByText('/ 20 Stück')).toBeInTheDocument()
    expect(screen.getByText('4 Stück ohne Gewinner')).toBeInTheDocument()
    // a11y (axe aria-progressbar-name): the drawn-share bar needs an accessible name.
    expect(screen.getByRole('progressbar', { name: 'Anteil ausgeloster Preise' })).toBeInTheDocument()
    expect(screen.getByText('75')).toBeInTheDocument()
    expect(screen.getByText('12 von 16 Stück mit Gewinner ausgeliefert')).toBeInTheDocument()
  })

  it('shows a dash for the delivery rate when no unit has a winner', async () => {
    serveProgress({
      ...baseProgress,
      drawn_units: 0,
      unassigned_units: 20,
      delivered_units: 0,
      delivery_rate: null,
    })

    render(<ProgressKpiRow year={2026} />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByText('Noch keine Stücke mit Gewinner')).toBeInTheDocument()
    })
    expect(screen.getByText('–')).toBeInTheDocument()
  })

  it('shows "no draw yet" before the draw', async () => {
    serveProgress({
      ...baseProgress,
      has_draw: false,
      drawn_units: 0,
      unassigned_units: 0,
      delivered_units: 0,
      delivery_rate: null,
    })

    render(<ProgressKpiRow year={2026} />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByText('Noch keine Auslosung')).toBeInTheDocument()
    })
  })

  it('shows an empty state when the year has no prizes and no draw', async () => {
    serveProgress({
      ...baseProgress,
      item_count: 0,
      unit_count: 0,
      total_value: 0,
      has_draw: false,
      drawn_units: 0,
      unassigned_units: 0,
      delivered_units: 0,
      delivery_rate: null,
    })

    render(<ProgressKpiRow year={2026} />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByText('Für 2026 sind noch keine Preise erfasst.')).toBeInTheDocument()
    })
  })

  it('shows the translated error_code message when the request fails', async () => {
    server.use(
      http.get('*/api/dashboard/progress', () => {
        return HttpResponse.json({ error_code: 'dashboard.invalid_year' }, { status: 400 })
      })
    )

    render(<ProgressKpiRow year={2026} />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(
        screen.getByText('Ungültiges Jahr. Erlaubt sind Jahre von 2020 bis 2100.')
      ).toBeInTheDocument()
    })
  })
})
