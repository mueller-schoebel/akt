import { describe, it, expect } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import i18n from '@shared/i18n/i18n'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import type { DashboardDeliveryByDay, DeliveryDay } from '@shared/types'
import { DeliveryByDayChart } from './DeliveryByDayChart'

/**
 * Test wrapper providing i18n and the antd App context.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

/**
 * Builds 24 door days, overriding the given ones.
 * @param overrides - Units of selected days.
 * @returns All 24 days.
 */
function buildDays(overrides: DeliveryDay[]): DeliveryDay[] {
  return Array.from({ length: 24 }, (_, index) => {
    const day = index + 1
    return overrides.find((d) => d.day === day) ?? { day, offen: 0, verteilt: 0, problem: 0 }
  })
}

const baseData: DashboardDeliveryByDay = {
  year: 2026,
  has_draw: true,
  days: buildDays([
    { day: 3, offen: 4, verteilt: 2, problem: 1 },
    { day: 7, offen: 0, verteilt: 5, problem: 0 },
  ]),
  unassigned_units: 2,
}

/**
 * Serves `data` for the delivery endpoint and records the requested year.
 * @param data - The response body.
 * @returns The list the requested `year` query values are pushed to.
 */
function serveDelivery(data: DashboardDeliveryByDay) {
  const years: (string | null)[] = []
  server.use(
    http.get('*/api/dashboard/delivery-by-day', ({ request }) => {
      years.push(new URL(request.url).searchParams.get('year'))
      return HttpResponse.json(data)
    })
  )
  return years
}

describe('DeliveryByDayChart', () => {
  it('renders the chart card with a text alternative and the unassigned note', async () => {
    const years = serveDelivery(baseData)

    render(<DeliveryByDayChart year={2026} />, { wrapper: TestWrapper })

    expect(await screen.findByText('Auslieferungen je Türchen-Tag')).toBeInTheDocument()
    expect(years).toEqual(['2026'])
    expect(
      await screen.findByRole('img', {
        name: 'Gestapeltes Balkendiagramm der Stück mit Gewinner je Türchen-Tag 1 bis 24 nach Status. Insgesamt 4 offen, 7 verteilt, 1 mit Problem.',
      })
    ).toBeInTheDocument()
    expect(screen.getByText('Nicht enthalten: 2 Stück ohne Gewinner.')).toBeInTheDocument()
  })

  it('shows the figures as a table with only the days that have units', async () => {
    serveDelivery(baseData)

    render(<DeliveryByDayChart year={2026} />, { wrapper: TestWrapper })

    fireEvent.click(await screen.findByText('Zahlen als Tabelle anzeigen'))

    const table = await screen.findByRole('table')
    const headers = within(table).getAllByRole('columnheader').map((h) => h.textContent)
    expect(headers).toEqual(['Tag', 'Offen', 'Verteilt', 'Problem'])
    const rows = within(table).getAllByRole('row')
    // header, day 3, day 7, total
    expect(rows).toHaveLength(4)
    expect(within(rows[1]).getAllByRole('cell').map((c) => c.textContent)).toEqual([
      '3',
      '4',
      '2',
      '1',
    ])
    expect(within(rows[3]).getAllByRole('cell').map((c) => c.textContent)).toEqual([
      'Summe',
      '4',
      '7',
      '1',
    ])
  })

  it('hides the unassigned note when every unit has a winner', async () => {
    serveDelivery({ ...baseData, unassigned_units: 0 })

    render(<DeliveryByDayChart year={2026} />, { wrapper: TestWrapper })

    await screen.findByText('Zahlen als Tabelle anzeigen')
    expect(screen.queryByText(/Stück ohne Gewinner/)).not.toBeInTheDocument()
  })

  it('shows an empty state before the draw', async () => {
    serveDelivery({ ...baseData, has_draw: false, days: buildDays([]), unassigned_units: 0 })

    render(<DeliveryByDayChart year={2026} />, { wrapper: TestWrapper })

    expect(await screen.findByText('Für 2026 gibt es noch keine Auslosung.')).toBeInTheDocument()
    expect(screen.queryByRole('img')).not.toBeInTheDocument()
  })

  it('shows the translated error_code message when the request fails', async () => {
    server.use(
      http.get('*/api/dashboard/delivery-by-day', () => {
        return HttpResponse.json({ error_code: 'dashboard.invalid_year' }, { status: 400 })
      })
    )

    render(<DeliveryByDayChart year={2026} />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(
        screen.getByText('Ungültiges Jahr. Erlaubt sind Jahre von 2020 bis 2100.')
      ).toBeInTheDocument()
    })
  })
})
