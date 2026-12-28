/**
 * RegisterScreen tests.
 */

import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import i18n from '../../i18n/i18n'
import { RegisterScreen } from './RegisterScreen'
import { getAuthSession } from '../../utils/authSession'

function renderAt(path: string) {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/kunde/:orgSlug/register" element={<RegisterScreen />} />
          <Route path="/kunde/:orgSlug" element={<div>Calendar Screen</div>} />
          <Route path="/kunde/:orgSlug/claim/:secret" element={<div>Claim Screen</div>} />
          <Route path="/register" element={<RegisterScreen />} />
          <Route path="/" element={<div>Landing Screen</div>} />
        </Routes>
      </MemoryRouter>
    </I18nextProvider>
  )
}

describe('RegisterScreen', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('registers and redirects to the calendar by default', async () => {
    server.use(
      http.post('*/api/public/customer-portal/account/register', () =>
        HttpResponse.json(
          {
            access_token: 'my-token',
            account: { id: 'abc', email: 'buyer@example.com', first_name: null, last_name: null },
          },
          { status: 201 }
        )
      )
    )

    renderAt('/kunde/test-org/register')

    fireEvent.change(screen.getByLabelText(/E-Mail-Adresse/i), {
      target: { value: 'buyer@example.com' },
    })
    fireEvent.change(screen.getByLabelText(/Passwort/i), {
      target: { value: 'SecurePass123!' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Konto erstellen/i }))

    await waitFor(() => {
      expect(screen.getByText('Calendar Screen')).toBeInTheDocument()
    })
    expect(getAuthSession().accessToken).toBe('my-token')
  })

  it('redirects to the redirect param (e.g. back to a pending claim) when present', async () => {
    server.use(
      http.post('*/api/public/customer-portal/account/register', () =>
        HttpResponse.json({
          access_token: 'my-token',
          account: { id: 'abc', email: 'buyer@example.com', first_name: null, last_name: null },
        })
      )
    )

    renderAt('/kunde/test-org/register?redirect=%2Fkunde%2Ftest-org%2Fclaim%2Fthe-secret')

    fireEvent.change(screen.getByLabelText(/E-Mail-Adresse/i), {
      target: { value: 'buyer@example.com' },
    })
    fireEvent.change(screen.getByLabelText(/Passwort/i), {
      target: { value: 'SecurePass123!' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Konto erstellen/i }))

    await waitFor(() => {
      expect(screen.getByText('Claim Screen')).toBeInTheDocument()
    })
  })

  it('registers at the global /register (no orgSlug) and falls back to the landing screen', async () => {
    server.use(
      http.post('*/api/public/customer-portal/account/register', () =>
        HttpResponse.json(
          {
            access_token: 'my-token',
            account: { id: 'abc', email: 'buyer@example.com', first_name: null, last_name: null },
          },
          { status: 201 }
        )
      )
    )

    renderAt('/register')

    fireEvent.change(screen.getByLabelText(/E-Mail-Adresse/i), {
      target: { value: 'buyer@example.com' },
    })
    fireEvent.change(screen.getByLabelText(/Passwort/i), {
      target: { value: 'SecurePass123!' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Konto erstellen/i }))

    await waitFor(() => {
      expect(screen.getByText('Landing Screen')).toBeInTheDocument()
    })
  })

  it('links to the global /login when rendered without an orgSlug', () => {
    renderAt('/register')

    expect(screen.getByRole('link', { name: /Anmelden/i })).toHaveAttribute('href', '/login')
  })

  it('shows a translated error, never the raw backend message, on duplicate email', async () => {
    server.use(
      http.post('*/api/public/customer-portal/account/register', () =>
        HttpResponse.json(
          {
            error_code: 'customer_account.email_exists',
            message: 'raw backend message should never render',
          },
          { status: 409 }
        )
      )
    )

    renderAt('/kunde/test-org/register')

    fireEvent.change(screen.getByLabelText(/E-Mail-Adresse/i), {
      target: { value: 'dup@example.com' },
    })
    fireEvent.change(screen.getByLabelText(/Passwort/i), {
      target: { value: 'SecurePass123!' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Konto erstellen/i }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Diese E-Mail-Adresse ist bereits registriert.'
      )
    })
    expect(screen.queryByText(/raw backend message/)).not.toBeInTheDocument()
  })

  it.each([
    ['user.email_invalid', 'Bitte gib eine gültige E-Mail-Adresse ein.'],
    ['customer_account.password_too_long', 'Das Passwort ist zu lang'],
  ])('translates %s instead of showing the backend text', async (errorCode, expected) => {
    server.use(
      http.post('*/api/public/customer-portal/account/register', () =>
        HttpResponse.json(
          { error_code: errorCode, message: 'raw backend message should never render' },
          { status: 400 }
        )
      )
    )

    renderAt('/kunde/test-org/register')

    // "a@b" passes the browser's type="email" check but not the backend's (no TLD).
    fireEvent.change(screen.getByLabelText(/E-Mail-Adresse/i), { target: { value: 'a@b' } })
    fireEvent.change(screen.getByLabelText(/Passwort/i), { target: { value: 'SecurePass123!' } })
    fireEvent.click(screen.getByRole('button', { name: /Konto erstellen/i }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(expected)
    })
    expect(screen.queryByText(/raw backend message/)).not.toBeInTheDocument()
  })
})
