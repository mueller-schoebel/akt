import { beforeEach, describe, it, expect } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import type { UsageStats, UsageStatsDrawsPerMonth } from '@shared/types'
import { UsageStatsPanel } from './UsageStatsPanel'

const URL = '*/api/admin/organizations/usage-stats'

/**
 * Test wrapper providing the i18n context UsageStatsPanel needs.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return <I18nextProvider i18n={i18n}>{children}</I18nextProvider>
}

/**
 * Builds 12 months (Jan-Dec 2026) with the given counts, 0 elsewhere.
 * @param counts - Draw counts by month key.
 * @returns The 12-month series.
 */
function buildMonths(counts: Record<string, number> = {}): UsageStatsDrawsPerMonth[] {
  return Array.from({ length: 12 }, (_, index) => {
    const month = `2026-${String(index + 1).padStart(2, '0')}`
    return { month, count: counts[month] ?? 0 }
  })
}

const baseStats: UsageStats = {
  active_organizations: 5,
  events_by_type: {
    'draw.started': 12,
    'item.created': 340,
    'donator.created': 20,
    'customer.created': 900,
    'auth.login': 1500,
  },
  draws_per_month: buildMonths({ '2026-08': 3, '2026-11': 9 }),
  organization_states: { created: 7, active: 5, soft_deleted: 2, demo: 1 },
}

/**
 * Serves the given usage stats from the MSW handler.
 * @param stats - The response body.
 */
function serve(stats: UsageStats) {
  server.use(http.get(URL, () => HttpResponse.json(stats)))
}

/**
 * Finds a stat tile's card by its title.
 * @param title - The translated tile title.
 * @returns The tile's card element.
 */
function tile(title: string): HTMLElement {
  return screen.getByText(title).closest('.ant-card') as HTMLElement
}

describe('UsageStatsPanel', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('de')
  })

  it('renders the organization states with demo shown separately', async () => {
    serve(baseStats)

    render(<UsageStatsPanel />, { wrapper: TestWrapper })

    await screen.findByText('Organisationen angelegt')
    expect(within(tile('Organisationen angelegt')).getByText('7')).toBeInTheDocument()
    expect(within(tile('Aktive Organisationen')).getByText('5')).toBeInTheDocument()
    expect(
      within(tile('Organisationen gelöscht (wiederherstellbar)')).getByText('2')
    ).toBeInTheDocument()
    expect(within(tile('Demo-Organisationen')).getByText('1')).toBeInTheDocument()
    expect(screen.getByText(/Alle Zahlen ohne Demo-Organisationen/)).toBeInTheDocument()
  })

  it('renders the usage tiles with fetched data', async () => {
    serve(baseStats)

    const { container } = render(<UsageStatsPanel />, { wrapper: TestWrapper })

    await screen.findByText('Auslosungen gestartet')
    expect(within(tile('Auslosungen gestartet')).getByText('12')).toBeInTheDocument()
    expect(within(tile('Preise angelegt')).getByText('340')).toBeInTheDocument()
    expect(within(tile('Kunden angelegt')).getByText('900')).toBeInTheDocument()
    // Ant Design's Statistic groups large values ("1,500", antd's fixed separator),
    // so it's not a single text node; assert on the rendered text instead.
    expect(container.textContent).toContain('1,500')
  })

  it('renders the draws-per-month chart with a summary and a table', async () => {
    serve(baseStats)

    render(<UsageStatsPanel />, { wrapper: TestWrapper })

    await screen.findByText('Auslosungen je Monat (letzte 12 Monate)')
    expect(
      screen.getByRole('img', {
        name: 'Balkendiagramm: 12 gestartete Auslosungen in den letzten 12 Monaten, höchstens 9 in einem Monat.',
      })
    ).toBeInTheDocument()

    fireEvent.click(screen.getByText('Zahlen als Tabelle anzeigen'))

    const table = await screen.findByRole('table')
    expect(within(table).getByText('August 2026')).toBeInTheDocument()
    expect(within(table).getByText('November 2026')).toBeInTheDocument()
    expect(within(table).getByText('Summe')).toBeInTheDocument()
    expect(within(table).getAllByRole('row')).toHaveLength(14) // header + 12 months + total
  })

  it('labels the chart in English when the language is English', async () => {
    await i18n.changeLanguage('en')
    serve(baseStats)

    render(<UsageStatsPanel />, { wrapper: TestWrapper })

    expect(await screen.findByText('Draws per month (last 12 months)')).toBeInTheDocument()
    expect(screen.getByText('Demo Organizations')).toBeInTheDocument()
  })

  it('shows an empty state on an empty platform', async () => {
    serve({
      active_organizations: 0,
      events_by_type: {},
      draws_per_month: buildMonths(),
      organization_states: { created: 0, active: 0, soft_deleted: 0, demo: 0 },
    })

    render(<UsageStatsPanel />, { wrapper: TestWrapper })

    expect(
      await screen.findByText('In den letzten 12 Monaten wurde keine Auslosung gestartet.')
    ).toBeInTheDocument()
    expect(within(tile('Auslosungen gestartet')).getByText('0')).toBeInTheDocument()
    expect(screen.queryByRole('img', { name: /Balkendiagramm/ })).not.toBeInTheDocument()
  })

  it('shows a loading card while the request is pending', async () => {
    server.use(http.get(URL, () => new Promise<Response>(() => {})))

    const { container } = render(<UsageStatsPanel />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(container.querySelector('.ant-card-loading')).toBeInTheDocument()
    })
  })

  it('shows a translated error message when the request fails', async () => {
    server.use(
      http.get(URL, () =>
        HttpResponse.json({ error_code: 'auth.super_admin_required' }, { status: 403 })
      )
    )

    render(<UsageStatsPanel />, { wrapper: TestWrapper })

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Diese Aktion erfordert Super-Admin-Rechte.')
  })
})
