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

  describe('with a shorter period', () => {
    /**
     * Enters 12 months for customers and saves.
     * @param preview - Response of the preview request.
     * @param typed - Values the field passes through while typing.
     * @returns Recorded preview queries and saved bodies.
     */
    const save = async (preview: () => Response, typed = ['12']) => {
      const previews: string[] = []
      const saves: unknown[] = []
      server.use(
        http.get('*/api/organizations/me/retention', () =>
          HttpResponse.json({ ...settings, customer_retention_months: 24 })
        ),
        http.get('*/api/organizations/me/retention/preview', ({ request }) => {
          previews.push(new URL(request.url).search)
          return preview()
        }),
        http.put('*/api/organizations/me/retention', async ({ request }) => {
          saves.push(await request.json())
          return HttpResponse.json(settings)
        })
      )
      render(<RetentionSettingsCard />, { wrapper: TestWrapper })
      await screen.findByText(/Würde aktuell/)
      const input = screen.getByLabelText('Kunden Monate')
      for (const value of typed) fireEvent.change(input, { target: { value } })
      fireEvent.blur(input)
      fireEvent.click(screen.getByRole('button', { name: 'Fristen speichern' }))
      return { previews, saves }
    }
    const shortened = () =>
      HttpResponse.json({
        shortened: true,
        periods: [{ group: 'customers', old_months: 24, new_months: 12 }],
        additional_customers: 6,
        additional_donors: 0,
        affected_customers: 8,
        affected_donors: 2,
        spared_customers_open_prize: 1,
      })

    it('shows the effect and saves only after confirming', async () => {
      const { previews, saves } = await save(shortened)

      expect(
        await screen.findByText(/sind 8 Kunden und 2 Spender beim nächsten täglichen Lauf fällig/)
      ).toBeInTheDocument()
      expect(screen.getByText('Kunden: 24 → 12 Monate')).toBeInTheDocument()
      expect(screen.getByText(/Neu hinzu kommen .* 6 Kunden und 0 Spender/)).toBeInTheDocument()
      expect(screen.getByText(/Kundenkonten.*Logos/)).toBeInTheDocument()
      expect(previews).toEqual(['?customer_retention_months=12&donor_retention_months=default'])
      expect(saves).toHaveLength(0)

      fireEvent.click(screen.getByRole('button', { name: 'Frist verkürzen' }))
      await waitFor(() =>
        expect(saves).toEqual([{ customer_retention_months: 12, donor_retention_months: null }])
      )
      expect(await screen.findByText('Aufbewahrungsfristen gespeichert')).toBeInTheDocument()
    })

    it.each([[['5', '50', '500']], [['500']]])(
      'previews and saves the value the field shows after typing %j',
      async (typed) => {
        const { previews, saves } = await save(
          () => HttpResponse.json({ shortened: false, periods: [] }),
          typed
        )
        await waitFor(() =>
          expect(saves).toEqual([{ customer_retention_months: 120, donor_retention_months: null }])
        )
        expect(previews).toEqual(['?customer_retention_months=120&donor_retention_months=default'])
      }
    )

    it('locks the fields until the dialog is answered', async () => {
      await save(shortened)

      expect(screen.getByLabelText('Kunden Monate')).toBeDisabled()
      expect(screen.getByLabelText('Kunden')).toBeDisabled()
      expect(screen.getByLabelText('Spender')).toBeDisabled()

      fireEvent.click(await screen.findByRole('button', { name: 'Abbrechen' }))
      await waitFor(() => expect(screen.getByLabelText('Kunden Monate')).toBeEnabled())
      expect(screen.getByLabelText('Spender')).toBeEnabled()
    })

    it('saves nothing on cancel and keeps the entered value', async () => {
      const { saves } = await save(shortened)

      fireEvent.click(await screen.findByRole('button', { name: 'Abbrechen' }))

      await waitFor(() =>
        expect(screen.getByRole('button', { name: 'Fristen speichern' })).not.toHaveClass(
          'ant-btn-loading'
        )
      )
      expect(saves).toHaveLength(0)
      expect(screen.getByLabelText('Kunden Monate')).toHaveValue('12')
    })

    it('saves nothing if the preview fails', async () => {
      const { saves } = await save(() => HttpResponse.json({}, { status: 500 }))

      await waitFor(() =>
        expect(screen.getByRole('button', { name: 'Fristen speichern' })).not.toHaveClass(
          'ant-btn-loading'
        )
      )
      expect(saves).toHaveLength(0)
    })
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
