import { describe, it, expect } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import i18n from '@shared/i18n/i18n'
import { server } from '@/tests/mswServer'
import { RetentionDefaultsSetting } from './RetentionDefaultsSetting'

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

/**
 * Serves a preview and records what is previewed and saved.
 * @param preview - Fields that differ from an empty preview.
 * @returns The recorded query strings and request bodies.
 */
function recordRequests(preview: Record<string, unknown>) {
  const previews: string[] = []
  const saves: unknown[] = []
  server.use(
    http.get('*/api/admin/settings/retention-defaults/preview', ({ request }) => {
      previews.push(new URL(request.url).search)
      return HttpResponse.json({
        shortened: true,
        periods: [{ group: 'customers', old_months: 36, new_months: 24 }],
        additional_customers: 4,
        additional_donors: 0,
        affected_organizations: 2,
        affected_customers: 5,
        affected_donors: 1,
        spared_customers_open_prize: 3,
        unchecked_organizations: 0,
        ...preview,
      })
    }),
    http.put('*/api/admin/settings/retention-defaults', async ({ request }) => {
      const body = (await request.json()) as Record<string, unknown>
      saves.push(body)
      return HttpResponse.json(body)
    })
  )
  return { previews, saves }
}

/**
 * Renders the setting and enters a new customer default.
 * @param value - The months to enter.
 * @returns The input element.
 */
async function changeCustomers(value: string) {
  render(<RetentionDefaultsSetting />, { wrapper: TestWrapper })
  const input = screen.getByLabelText('Kunden')
  await waitFor(() => expect(input).toHaveValue('36'))
  fireEvent.change(input, { target: { value } })
  fireEvent.blur(input)
  return input
}

describe('RetentionDefaultsSetting', () => {
  it('shows the effect of a shorter default and saves only after confirming', async () => {
    const { previews, saves } = recordRequests({})
    await changeCustomers('24')

    expect(
      await screen.findByText(/5 Kunden und 1 Spender in 2 Organisationen ohne eigene Frist/)
    ).toBeInTheDocument()
    expect(screen.getByText('Kunden: 36 → 24 Monate')).toBeInTheDocument()
    expect(screen.queryByText(/Spender: /)).not.toBeInTheDocument()
    expect(screen.getByText(/Neu hinzu kommen .* 4 Kunden und 0 Spender/)).toBeInTheDocument()
    expect(screen.getByText(/Kundenkonten.*Logos/)).toBeInTheDocument()
    expect(screen.queryByText(/konnten nicht geprüft werden/)).not.toBeInTheDocument()
    expect(previews).toEqual(['?customer_retention_months=24&donor_retention_months=72'])
    expect(saves).toHaveLength(0)

    fireEvent.click(screen.getByRole('button', { name: 'Frist verkürzen' }))
    await waitFor(() =>
      expect(saves).toEqual([{ customer_retention_months: 24, donor_retention_months: 72 }])
    )
    expect(await screen.findByText('Standard-Aufbewahrung gespeichert')).toBeInTheDocument()
  })

  it('asks even if nobody is due yet, and restores the value on cancel', async () => {
    const { saves } = recordRequests({ affected_customers: 0, affected_donors: 0 })
    const input = await changeCustomers('24')

    fireEvent.click(await screen.findByRole('button', { name: 'Abbrechen' }))

    await waitFor(() => expect(input).toHaveValue('36'))
    expect(input).toBeEnabled()
    expect(saves).toHaveLength(0)
  })

  it('saves the value the field shows after it was limited to the maximum', async () => {
    const { previews, saves } = recordRequests({ shortened: false, periods: [] })
    render(<RetentionDefaultsSetting />, { wrapper: TestWrapper })
    const input = screen.getByLabelText('Kunden')
    await waitFor(() => expect(input).toHaveValue('36'))
    for (const value of ['5', '50', '500']) fireEvent.change(input, { target: { value } })
    fireEvent.blur(input)

    await waitFor(() =>
      expect(saves).toEqual([{ customer_retention_months: 120, donor_retention_months: 72 }])
    )
    expect(previews).toEqual(['?customer_retention_months=120&donor_retention_months=72'])
    expect(input).toHaveValue('120')
  })

  it('saves the maximum if only a too large value was entered', async () => {
    const { saves } = recordRequests({ shortened: false, periods: [] })
    const input = await changeCustomers('500')

    await waitFor(() =>
      expect(saves).toEqual([{ customer_retention_months: 120, donor_retention_months: 72 }])
    )
    expect(input).toHaveValue('120')
  })

  it('restores the saved value if the field is left empty', async () => {
    const { previews, saves } = recordRequests({})
    render(<RetentionDefaultsSetting />, { wrapper: TestWrapper })
    const input = screen.getByLabelText('Kunden')
    await waitFor(() => expect(input).toHaveValue('36'))
    fireEvent.change(input, { target: { value: '24' } })
    fireEvent.change(input, { target: { value: '' } })
    expect(input).toHaveValue('')
    fireEvent.blur(input)

    await waitFor(() => expect(input).toHaveValue('36'))
    expect(input).toBeEnabled()

    // A later change of the other field must not bring the discarded number back.
    const donors = screen.getByLabelText('Spender')
    fireEvent.change(donors, { target: { value: '60' } })
    fireEvent.blur(donors)
    await screen.findByRole('button', { name: 'Frist verkürzen' })
    expect(previews).toEqual(['?customer_retention_months=36&donor_retention_months=60'])
    expect(saves).toHaveLength(0)
  })

  it('says when organizations are missing in the numbers', async () => {
    recordRequests({ unchecked_organizations: 4 })
    await changeCustomers('24')

    expect(
      await screen.findByText(/4 Organisationen konnten nicht geprüft werden/)
    ).toBeInTheDocument()
  })

  it('does not save if the preview fails', async () => {
    const { saves } = recordRequests({})
    server.use(
      http.get('*/api/admin/settings/retention-defaults/preview', () => HttpResponse.error())
    )
    const input = await changeCustomers('24')

    await waitFor(() => expect(input).toHaveValue('36'))
    expect(saves).toHaveLength(0)
  })

  it('neither previews nor saves unchanged values, and asks only once per change', async () => {
    const { previews } = recordRequests({})
    render(<RetentionDefaultsSetting />, { wrapper: TestWrapper })
    const input = screen.getByLabelText('Kunden')
    await waitFor(() => expect(input).toHaveValue('36'))
    fireEvent.blur(input)

    fireEvent.change(input, { target: { value: '24' } })
    fireEvent.blur(input)
    fireEvent.blur(screen.getByLabelText('Spender'))

    await screen.findByRole('button', { name: 'Frist verkürzen' })
    expect(previews).toHaveLength(1)
  })

  it('loads the platform defaults', async () => {
    render(<RetentionDefaultsSetting />, { wrapper: TestWrapper })

    await waitFor(() => expect(screen.getByLabelText('Kunden')).toHaveValue('36'))
    expect(screen.getByLabelText('Spender')).toHaveValue('72')
  })

  it('saves a changed default on blur', async () => {
    let body: Record<string, unknown> | null = null
    server.use(
      http.put('*/api/admin/settings/retention-defaults', async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>
        return HttpResponse.json(body)
      })
    )
    render(<RetentionDefaultsSetting />, { wrapper: TestWrapper })
    await waitFor(() => expect(screen.getByLabelText('Kunden')).toHaveValue('36'))

    const input = screen.getByLabelText('Kunden')
    fireEvent.change(input, { target: { value: '48' } })
    fireEvent.blur(input)

    await waitFor(() => {
      expect(screen.getByText('Standard-Aufbewahrung gespeichert')).toBeInTheDocument()
    })
    expect(body).toEqual({ customer_retention_months: 48, donor_retention_months: 72 })
  })

  it('restores the value and shows a translated error on failure', async () => {
    server.use(
      http.put('*/api/admin/settings/retention-defaults', () =>
        HttpResponse.json({ error_code: 'retention.customer_months_invalid' }, { status: 400 })
      )
    )
    render(<RetentionDefaultsSetting />, { wrapper: TestWrapper })
    await waitFor(() => expect(screen.getByLabelText('Kunden')).toHaveValue('36'))

    const input = screen.getByLabelText('Kunden')
    fireEvent.change(input, { target: { value: '5' } })
    fireEvent.blur(input)

    await waitFor(() => {
      expect(screen.getByText(/Die Aufbewahrungsfrist für Kunden muss 0/)).toBeInTheDocument()
    })
    expect(screen.getByLabelText('Kunden')).toHaveValue('36')
  })
})
