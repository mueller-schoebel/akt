/**
 * LoginScreen tests.
 */

import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import i18n from '../../i18n/i18n'
import { LoginScreen } from './LoginScreen'
import { getAuthSession } from '../../utils/authSession'

function renderAt(path: string) {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/kunde/:orgSlug/login" element={<LoginScreen />} />
          <Route path="/kunde/:orgSlug" element={<div>Calendar Screen</div>} />
          <Route path="/kunde/:orgSlug/claim/:secret" element={<div>Claim Screen</div>} />
          <Route path="/login" element={<LoginScreen />} />
          <Route path="/" element={<div>Landing Screen</div>} />
        </Routes>
      </MemoryRouter>
    </I18nextProvider>
  )
}

describe('LoginScreen', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('logs in and redirects to the calendar by default', async () => {
    server.use(
      http.post('*/api/public/customer-portal/account/login', () =>
        HttpResponse.json({
          access_token: 'my-token',
          account: { id: 'abc', email: 'buyer@example.com', first_name: null, last_name: null },
        })
      )
    )

    renderAt('/kunde/test-org/login')

    fireEvent.change(screen.getByLabelText(/E-Mail-Adresse/i), {
      target: { value: 'buyer@example.com' },
    })
    fireEvent.change(screen.getByLabelText(/Passwort/i), {
      target: { value: 'SecurePass123!' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Anmelden/i }))

    await waitFor(() => {
      expect(screen.getByText('Calendar Screen')).toBeInTheDocument()
    })
    expect(getAuthSession().accessToken).toBe('my-token')
  })

  it('redirects to the redirect param when present', async () => {
    server.use(
      http.post('*/api/public/customer-portal/account/login', () =>
        HttpResponse.json({
          access_token: 'my-token',
          account: { id: 'abc', email: 'buyer@example.com', first_name: null, last_name: null },
        })
      )
    )

    renderAt('/kunde/test-org/login?redirect=%2Fkunde%2Ftest-org%2Fclaim%2Fthe-secret')

    fireEvent.change(screen.getByLabelText(/E-Mail-Adresse/i), {
      target: { value: 'buyer@example.com' },
    })
    fireEvent.change(screen.getByLabelText(/Passwort/i), {
      target: { value: 'SecurePass123!' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Anmelden/i }))

    await waitFor(() => {
      expect(screen.getByText('Claim Screen')).toBeInTheDocument()
    })
  })

  it('logs in at the global /login (no orgSlug) and falls back to the landing screen', async () => {
    server.use(
      http.post('*/api/public/customer-portal/account/login', () =>
        HttpResponse.json({
          access_token: 'my-token',
          account: { id: 'abc', email: 'buyer@example.com', first_name: null, last_name: null },
        })
      )
    )

    renderAt('/login')

    fireEvent.change(screen.getByLabelText(/E-Mail-Adresse/i), {
      target: { value: 'buyer@example.com' },
    })
    fireEvent.change(screen.getByLabelText(/Passwort/i), {
      target: { value: 'SecurePass123!' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Anmelden/i }))

    await waitFor(() => {
      expect(screen.getByText('Landing Screen')).toBeInTheDocument()
    })
  })

  it('links to the global /register when rendered without an orgSlug', () => {
    renderAt('/login')

    expect(screen.getByRole('link', { name: /Jetzt erstellen/i })).toHaveAttribute(
      'href',
      '/register'
    )
  })

  it('shows a translated error, never the raw backend message, on wrong credentials', async () => {
    server.use(
      http.post('*/api/public/customer-portal/account/login', () =>
        HttpResponse.json(
          {
            error_code: 'customer_account.invalid_credentials',
            message: 'raw backend message should never render',
          },
          { status: 401 }
        )
      )
    )

    renderAt('/kunde/test-org/login')

    fireEvent.change(screen.getByLabelText(/E-Mail-Adresse/i), {
      target: { value: 'buyer@example.com' },
    })
    fireEvent.change(screen.getByLabelText(/Passwort/i), {
      target: { value: 'WrongPass456!' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Anmelden/i }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'E-Mail-Adresse oder Passwort ist falsch.'
      )
    })
    expect(screen.queryByText(/raw backend message/)).not.toBeInTheDocument()
  })
})
