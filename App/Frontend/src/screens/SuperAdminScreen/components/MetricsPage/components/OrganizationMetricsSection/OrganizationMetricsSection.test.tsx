import { beforeEach, describe, expect, it } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import i18n from '@shared/i18n/i18n'
import type { OrganizationMetrics, OrganizationMetricsResponse } from '@shared/types'
import { server } from '@/tests/mswServer'
import { OrganizationMetricsSection } from './OrganizationMetricsSection'

const URL = '*/api/admin/metrics/organizations'

/**
 * Provides the i18n and Ant Design `App` context.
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
 * Builds one organization with a withheld customer week.
 * @param fields - Fields to override.
 * @returns The organization's figures.
 */
function buildOrganization(fields: Partial<OrganizationMetrics> = {}): OrganizationMetrics {
  return {
    id: 'org-1',
    name: 'Verein Nord',
    last_action_week: '2026-12-21',
    login_class: '6-20',
    metrics: {
      'draw.started': { total: 1, weeks: [0, 1, 0] },
      'item.created': { total: 42, weeks: [40, 2, 0] },
      'donator.created': { total: 3, weeks: [3, 0, 0] },
      'customer.created': { total: null, weeks: [8, null, 0] },
      'export.created': { total: 17, weeks: [0, 17, 0] },
    },
    ...fields,
  }
}

/**
 * Serves the given organizations from the MSW handler.
 * @param organizations - The response rows.
 */
function serve(organizations: OrganizationMetrics[]) {
  const body: OrganizationMetricsResponse = {
    weeks: ['2026-12-14', '2026-12-21', '2026-12-28'],
    min_group_size: 5,
    login_window_days: 30,
    organizations,
  }
  server.use(http.get(URL, () => HttpResponse.json(body)))
}

/** Waits until the list has finished loading. */
async function waitUntilLoaded() {
  await waitFor(() => {
    expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
  })
}

describe('OrganizationMetricsSection', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('de')
  })

  it('shows totals, the login class and the week of the last action', async () => {
    serve([buildOrganization()])

    render(<OrganizationMetricsSection />, { wrapper: TestWrapper })

    const row = (await screen.findByText('Verein Nord')).closest('tr') as HTMLElement
    expect(within(row).getByText('21.12.2026')).toBeInTheDocument()
    expect(within(row).getByText('6-20')).toBeInTheDocument()
    expect(within(row).getByText('42')).toBeInTheDocument()
    expect(within(row).getByText('mind. 9')).toBeInTheDocument()
    expect(screen.getAllByText('Exporte').length).toBeGreaterThan(0)
    expect(within(row).getByText('17')).toBeInTheDocument()
  })

  it('expands to single weeks, newest first, with withheld counts marked', async () => {
    serve([buildOrganization()])

    render(<OrganizationMetricsSection />, { wrapper: TestWrapper })
    const row = (await screen.findByText('Verein Nord')).closest('tr') as HTMLElement
    await waitUntilLoaded()
    fireEvent.click(within(row).getByRole('button'))

    const current = (await screen.findByText('28.12.2026 (laufend)')).closest('tr') as HTMLElement
    const previous = current.nextElementSibling as HTMLElement
    expect(within(previous).getByText('21.12.2026')).toBeInTheDocument()
    expect(within(previous).getByText('< 5')).toBeInTheDocument()
    expect(within(previous).getByText('17')).toBeInTheDocument()
  })

  it.each([
    ['de', /nur in dieser Ansicht/, /Exporte werden erst seit Einführung/],
    ['en', /only in this view/, /Exports are counted only since/],
  ])('says in %s what the figures do not cover', async (language, scope, exports) => {
    await i18n.changeLanguage(language)
    serve([])

    render(<OrganizationMetricsSection />, { wrapper: TestWrapper })

    expect(await screen.findByText(scope)).toBeInTheDocument()
    expect(screen.getByText(exports)).toBeInTheDocument()
    await waitUntilLoaded()
  })

  it('filters by name', async () => {
    serve([buildOrganization(), buildOrganization({ id: 'org-2', name: 'Verein Süd' })])

    render(<OrganizationMetricsSection />, { wrapper: TestWrapper })
    await screen.findByText('Verein Süd')
    const search = screen.getByPlaceholderText('Organisation suchen...')
    fireEvent.change(search, { target: { value: 'nord' } })
    fireEvent.keyDown(search, { key: 'Enter', code: 'Enter', keyCode: 13 })

    await waitFor(() => expect(screen.queryByText('Verein Süd')).not.toBeInTheDocument())
    expect(screen.getByText('Verein Nord')).toBeInTheDocument()
    await waitUntilLoaded()
  })

  it('shows quiet organizations without a last action, and offers no actions', async () => {
    serve([buildOrganization({ last_action_week: null, login_class: '0', metrics: {} })])

    render(<OrganizationMetricsSection />, { wrapper: TestWrapper })

    const row = (await screen.findByText('Verein Nord')).closest('tr') as HTMLElement
    expect(within(row).getByText('Keine')).toBeInTheDocument()
    expect(screen.queryByText('Aktionen')).not.toBeInTheDocument()
  })

  it('shows a translated error when the request fails', async () => {
    server.use(
      http.get(URL, () =>
        HttpResponse.json({ error_code: 'auth.super_admin_required' }, { status: 403 })
      )
    )

    render(<OrganizationMetricsSection />, { wrapper: TestWrapper })

    expect(
      await screen.findByText('Diese Aktion erfordert Super-Admin-Rechte.')
    ).toBeInTheDocument()
  })
})
