/**
 * ClaimScreen tests.
 */

import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import i18n from '../../i18n/i18n'
import { ClaimScreen } from './ClaimScreen'
import { setAuthSession } from '../../utils/authSession'

function renderAt(path: string) {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/kunde/:orgSlug/claim/:secret" element={<ClaimScreen />} />
        </Routes>
      </MemoryRouter>
    </I18nextProvider>
  )
}

describe('ClaimScreen', () => {
  beforeEach(() => {
    localStorage.clear()
    // Logged-in renders fetch the optional delivery-method options (HAP-44);
    // default to none so tests that don't care see the plain form.
    server.use(
      http.get('*/api/public/customer-portal/account/delivery-preference/test-org', () =>
        HttpResponse.json({ preferred_delivery_method: null, available_methods: [] })
      )
    )
  })

  it('prompts to log in or register when not authenticated', () => {
    renderAt('/kunde/test-org/claim/the-secret')

    expect(
      screen.getByText('Bitte melde dich an oder erstelle ein Konto, um deine Gewinnnummer zu registrieren.')
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Jetzt erstellen/i })).toHaveAttribute(
      'href',
      '/kunde/test-org/register?redirect=%2Fkunde%2Ftest-org%2Fclaim%2Fthe-secret'
    )
    expect(screen.getByRole('link', { name: /Bereits ein Konto/i })).toHaveAttribute(
      'href',
      '/kunde/test-org/login?redirect=%2Fkunde%2Ftest-org%2Fclaim%2Fthe-secret'
    )
  })

  it('automatically claims the ticket when the QR link already has the number', async () => {
    setAuthSession('my-token')
    let capturedAuth: string | null = null
    let capturedBody: { claim_secret: string; winning_number: number } | null = null
    server.use(
      http.post(
        '*/api/public/customer-portal/account/claim/test-org',
        async ({ request }) => {
          capturedAuth = request.headers.get('Authorization')
          capturedBody = (await request.json()) as typeof capturedBody
          return HttpResponse.json({ number: 7, year: 2026 })
        }
      )
    )

    renderAt('/kunde/test-org/claim/the-secret?number=7')

    await waitFor(() => {
      expect(screen.getByText('Gewinnnummer 7 erfolgreich registriert!')).toBeInTheDocument()
    })
    expect(capturedAuth).toBe('Bearer my-token')
    expect(capturedBody).toEqual({ claim_secret: 'the-secret', winning_number: 7 })
  })

  it('shows a number input requiring manual entry when the QR link has no number', async () => {
    setAuthSession('my-token')
    let capturedBody: { claim_secret: string; winning_number: number } | null = null
    server.use(
      http.post(
        '*/api/public/customer-portal/account/claim/test-org',
        async ({ request }) => {
          capturedBody = (await request.json()) as typeof capturedBody
          return HttpResponse.json({ number: 9, year: 2026 })
        }
      )
    )

    renderAt('/kunde/test-org/claim/the-secret')

    expect(screen.getByLabelText('Deine Gewinnnummer')).toBeInTheDocument()
    expect(capturedBody).toBeNull()

    fireEvent.change(screen.getByLabelText('Deine Gewinnnummer'), { target: { value: '9' } })
    fireEvent.click(screen.getByRole('button', { name: 'Registrieren' }))

    await waitFor(() => {
      expect(screen.getByText('Gewinnnummer 9 erfolgreich registriert!')).toBeInTheDocument()
    })
    expect(capturedBody).toEqual({ claim_secret: 'the-secret', winning_number: 9 })
  })

  it('rejects an invalid manually-entered number without calling the API', () => {
    setAuthSession('my-token')
    let called = false
    server.use(
      http.post('*/api/public/customer-portal/account/claim/test-org', () => {
        called = true
        return HttpResponse.json({ number: 1, year: 2026 })
      })
    )

    renderAt('/kunde/test-org/claim/the-secret')

    fireEvent.change(screen.getByLabelText('Deine Gewinnnummer'), { target: { value: '0' } })
    fireEvent.click(screen.getByRole('button', { name: 'Registrieren' }))

    expect(screen.getByRole('alert')).toHaveTextContent('Bitte gib eine gültige Gewinnnummer ein.')
    expect(called).toBe(false)
  })

  it('shows a translated error, never the raw backend message, on failure', async () => {
    setAuthSession('my-token')
    server.use(
      http.post('*/api/public/customer-portal/account/claim/test-org', () =>
        HttpResponse.json(
          {
            error_code: 'winning_number.already_claimed',
            message: 'raw backend message should never render',
          },
          { status: 409 }
        )
      )
    )

    renderAt('/kunde/test-org/claim/the-secret?number=7')

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Diese Gewinnnummer wurde bereits registriert.'
      )
    })
    expect(screen.queryByText(/raw backend message/)).not.toBeInTheDocument()
  })

  it('sends an optionally chosen preferred delivery method with a manual claim', async () => {
    setAuthSession('my-token')
    let capturedBody: Record<string, unknown> | null = null
    server.use(
      http.get('*/api/public/customer-portal/account/delivery-preference/test-org', () =>
        HttpResponse.json({ preferred_delivery_method: null, available_methods: ['Versand', 'Abholung'] })
      ),
      http.post('*/api/public/customer-portal/account/claim/test-org', async ({ request }) => {
        capturedBody = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ number: 9, year: 2026 })
      })
    )

    renderAt('/kunde/test-org/claim/the-secret')

    const select = await screen.findByLabelText('Bevorzugte Versandart (optional)')
    fireEvent.change(screen.getByLabelText('Deine Gewinnnummer'), { target: { value: '9' } })
    fireEvent.change(select, { target: { value: 'Abholung' } })
    fireEvent.click(screen.getByRole('button', { name: 'Registrieren' }))

    await waitFor(() => {
      expect(screen.getByText('Gewinnnummer 9 erfolgreich registriert!')).toBeInTheDocument()
    })
    expect(capturedBody).toEqual({
      claim_secret: 'the-secret',
      winning_number: 9,
      preferred_delivery_method: 'Abholung',
    })
  })
})
