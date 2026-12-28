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

describe('RetentionDefaultsSetting', () => {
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
