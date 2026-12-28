import { describe, it, expect } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import i18n from '@shared/i18n/i18n'
import { server } from '@/tests/mswServer'
import { RetentionSettingsCard } from './RetentionSettingsCard'

const settings = {
  customer_retention_months: null,
  donor_retention_months: null,
  effective_customer_months: 36,
  effective_donor_months: 72,
  default_customer_months: 36,
  default_donor_months: 72,
  min_months: 12,
  max_months: 120,
  affected_customers: 3,
  affected_donors: 2,
  spared_customers_open_prize: 1,
}

/**
 * Test wrapper with i18n and antd App.
 * @param props - Wrapper props.
 * @param props.children - Rendered tree.
 * @returns The wrapped tree.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

describe('RetentionSettingsCard', () => {
  it('explains the retention semantics in a help tooltip per field (AT-299)', async () => {
    server.use(http.get('*/api/organizations/me/retention', () => HttpResponse.json(settings)))

    render(<RetentionSettingsCard />, { wrapper: TestWrapper })

    await screen.findByText('Plattform-Standard (36 Monate)')
    const infos = screen.getAllByRole('button', { name: 'Hilfe' })
    expect(infos).toHaveLength(2)
    fireEvent.mouseEnter(infos[0])
    expect(await screen.findByRole('tooltip')).toHaveTextContent(/nicht umkehrbar/)
  })

  it('shows platform defaults and the read-only preview', async () => {
    server.use(http.get('*/api/organizations/me/retention', () => HttpResponse.json(settings)))

    render(<RetentionSettingsCard />, { wrapper: TestWrapper })

    expect(
      await screen.findByText('Würde aktuell 3 Kunden und 2 Spender betreffen.')
    ).toBeInTheDocument()
    expect(screen.getByText(/Weitere 1 Kunden warten wegen offener Gewinne/)).toBeInTheDocument()
    expect(screen.getByText('Plattform-Standard (36 Monate)')).toBeInTheDocument()
    expect(screen.getByText('Plattform-Standard (72 Monate)')).toBeInTheDocument()
  })

  it('saves "never" for donors and keeps customers on the default', async () => {
    let body: Record<string, unknown> | null = null
    server.use(
      http.get('*/api/organizations/me/retention', () => HttpResponse.json(settings)),
      http.put('*/api/organizations/me/retention', async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ ...settings, donor_retention_months: 0, affected_donors: 0 })
      })
    )

    render(<RetentionSettingsCard />, { wrapper: TestWrapper })
    await screen.findByText(/Würde aktuell/)

    const donorSelect = screen.getByLabelText('Spender')
    fireEvent.mouseDown(donorSelect)
    fireEvent.click(await screen.findByTitle('Unbegrenzt (nie anonymisieren)'))
    fireEvent.click(screen.getByRole('button', { name: 'Fristen speichern' }))

    await waitFor(() => {
      expect(screen.getByText('Aufbewahrungsfristen gespeichert')).toBeInTheDocument()
    })
    expect(body).toEqual({ customer_retention_months: null, donor_retention_months: 0 })
    expect(screen.getByText('Würde aktuell 3 Kunden und 0 Spender betreffen.')).toBeInTheDocument()
  })

  it('offers a numeric input for a custom period', async () => {
    server.use(http.get('*/api/organizations/me/retention', () => HttpResponse.json(settings)))

    render(<RetentionSettingsCard />, { wrapper: TestWrapper })
    await screen.findByText(/Würde aktuell/)

    fireEvent.mouseDown(screen.getByLabelText('Kunden'))
    fireEvent.click(await screen.findAllByTitle('Eigene Frist').then((nodes) => nodes[0]))

    expect(screen.getByLabelText('Kunden Monate')).toHaveValue('36')
  })

  it('shows a translated error when saving fails', async () => {
    server.use(
      http.get('*/api/organizations/me/retention', () => HttpResponse.json(settings)),
      http.put('*/api/organizations/me/retention', () =>
        HttpResponse.json({ error_code: 'retention.donor_months_invalid' }, { status: 400 })
      )
    )

    render(<RetentionSettingsCard />, { wrapper: TestWrapper })
    await screen.findByText(/Würde aktuell/)
    fireEvent.click(screen.getByRole('button', { name: 'Fristen speichern' }))

    await waitFor(() => {
      expect(
        screen.getByText(
          /Die Aufbewahrungsfrist für Spender muss 0 \(unbegrenzt\) oder zwischen 12 und 120/
        )
      ).toBeInTheDocument()
    })
  })
})
