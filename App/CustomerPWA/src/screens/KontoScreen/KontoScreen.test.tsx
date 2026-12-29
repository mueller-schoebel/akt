/**
 * KontoScreen tests.
 */

import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import i18n from '../../i18n/i18n'
import { KontoScreen } from './KontoScreen'
import { AccountDeletedNotice } from '../../components'
import { getAuthSession, setAuthSession, setRestoring } from '../../utils/authSession'

function renderAt(path: string) {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={[path]}>
        <AccountDeletedNotice />
        <Routes>
          <Route path="/kunde/:orgSlug/konto" element={<KontoScreen />} />
          <Route path="/kunde/:orgSlug" element={<div>Calendar Screen</div>} />
        </Routes>
      </MemoryRouter>
    </I18nextProvider>
  )
}

describe('KontoScreen', () => {
  beforeEach(() => {
    localStorage.clear()
    // Every logged-in test also renders the NotificationSettings section,
    // which fires its own GET on mount — a default handler here keeps the
    // existing contact-details tests (which don't care about this section)
    // from failing MSW's onUnhandledRequest: 'error'. Tests that do care
    // override this with their own server.use(...).
    server.use(
      http.get(
        '*/api/public/customer-portal/account/notification-preferences',
        () => HttpResponse.json({ notify_on_win: true, notify_on_door_open: false })
      ),
      http.get('*/api/public/customer-portal/account/delivery-preference/test-org', () =>
        HttpResponse.json({ preferred_delivery_method: null, available_methods: [] })
      )
    )
  })

  it('renders the login form when logged out', () => {
    renderAt('/kunde/test-org/konto')

    expect(screen.getByLabelText(/E-Mail-Adresse/i)).toBeInTheDocument()
  })

  it('shows a loading state, not the login form, while the session is restored', () => {
    setRestoring(true)

    renderAt('/kunde/test-org/konto')

    expect(screen.getByText('Wird geladen …')).toBeInTheDocument()
    expect(screen.queryByLabelText(/E-Mail-Adresse/i)).not.toBeInTheDocument()
  })

  it('renders a logout action when logged in, and logs out on click', async () => {
    setAuthSession('my-token')
    let logoutCalled = false
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          first_name: null,
          last_name: null,
          street: null,
          city: null,
          postal_code: null,
          pending_contact_change: null,
        })
      ),
      http.post('*/api/public/customer-portal/account/session/logout', () => {
        logoutCalled = true
        return HttpResponse.json({ message: 'Logout successful' })
      })
    )

    renderAt('/kunde/test-org/konto')

    expect(screen.queryByLabelText(/E-Mail-Adresse/i)).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Abmelden/i }))

    expect(screen.getByText('Calendar Screen')).toBeInTheDocument()
    await waitFor(() => expect(logoutCalled).toBe(true))
    expect(getAuthSession().accessToken).toBeNull()
  })

  it('removes this device push subscription before revoking the token on logout', async () => {
    setAuthSession('my-token')
    const order: string[] = []
    const browserUnsubscribe = vi.fn(async () => {
      order.push('browser')
      return true
    })
    Object.defineProperty(navigator, 'serviceWorker', {
      configurable: true,
      value: {
        getRegistration: vi.fn().mockResolvedValue({
          pushManager: {
            getSubscription: vi.fn().mockResolvedValue({
              endpoint: 'https://push.example.com/abc',
              unsubscribe: browserUnsubscribe,
            }),
          },
        }),
      },
    })
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          first_name: null,
          last_name: null,
          street: null,
          city: null,
          postal_code: null,
          pending_contact_change: null,
        })
      ),
      http.post('*/api/public/customer-portal/account/push/unsubscribe', ({ request }) => {
        order.push(`backend-unsubscribe:${request.headers.get('Authorization')}`)
        return new HttpResponse(null, { status: 204 })
      }),
      http.post('*/api/public/customer-portal/account/session/logout', () => {
        order.push('logout')
        return HttpResponse.json({ message: 'Logout successful' })
      })
    )

    renderAt('/kunde/test-org/konto')
    fireEvent.click(screen.getByRole('button', { name: /Abmelden/i }))

    await waitFor(() => expect(order).toContain('logout'))
    expect(order).toEqual(['backend-unsubscribe:Bearer my-token', 'browser', 'logout'])
    Object.defineProperty(navigator, 'serviceWorker', { configurable: true, value: undefined })
  })

  it.each([
    [false, 'Deine Daten in dieser Veranstaltung und dein Konto wurden gelöscht.'],
    [
      true,
      'Deine persönlichen Daten in dieser Veranstaltung wurden anonymisiert und dein Konto wurde gelöscht.',
    ],
  ])('confirms on the calendar that data and login are gone (anonymized: %s)', async (anonymized, text) => {
    setAuthSession('my-token')
    const browserUnsubscribe = vi.fn().mockResolvedValue(true)
    Object.defineProperty(navigator, 'serviceWorker', {
      configurable: true,
      value: {
        getRegistration: vi.fn().mockResolvedValue({
          pushManager: {
            getSubscription: vi.fn().mockResolvedValue({ unsubscribe: browserUnsubscribe }),
          },
        }),
      },
    })
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () => HttpResponse.json({})),
      http.delete('*/api/public/customer-portal/account/account/org-data/test-org', () =>
        HttpResponse.json({ deleted: !anonymized, anonymized, account_deleted: true })
      )
    )

    renderAt('/kunde/test-org/konto')
    expect(screen.queryByText(text)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Meine Daten in dieser Veranstaltung löschen' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Endgültig löschen' }))

    expect(await screen.findByText(text)).toBeInTheDocument()
    expect(screen.getByText('Calendar Screen')).toBeInTheDocument()
    expect(getAuthSession().accessToken).toBeNull()
    await waitFor(() => expect(browserUnsubscribe).toHaveBeenCalledTimes(1))
    Object.defineProperty(navigator, 'serviceWorker', { configurable: true, value: undefined })
  })

  it('loads and pre-fills the contact form when logged in', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          first_name: 'Ada',
          last_name: 'Lovelace',
          street: 'Main St 1',
          city: 'Berlin',
          postal_code: '10115',
          pending_contact_change: null,
        })
      )
    )

    renderAt('/kunde/test-org/konto')

    await waitFor(() => {
      expect(screen.getByLabelText('Vorname')).toHaveValue('Ada')
    })
    expect(screen.getByLabelText('Stadt')).toHaveValue('Berlin')
    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
    expect(screen.getByText('AL')).toBeInTheDocument()
  })

  it('displays user email in the profile card when available', async () => {
    setAuthSession('my-token', 'ada@example.com')
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          first_name: 'Ada',
          last_name: 'Lovelace',
          street: null,
          city: null,
          postal_code: null,
          pending_contact_change: null,
        })
      )
    )

    renderAt('/kunde/test-org/konto')

    await waitFor(() => {
      expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
    })
    expect(screen.getByText('ada@example.com')).toBeInTheDocument()
    expect(screen.getByText('AL')).toBeInTheDocument()
  })

  it('shows a translated error and no form when the initial contact GET fails', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json(
          { error_code: 'internal_error', message: 'Server error' },
          { status: 500 }
        )
      )
    )

    renderAt('/kunde/test-org/konto')

    await waitFor(() => {
      expect(
        screen.getByText('Etwas ist schiefgelaufen. Bitte versuche es später erneut.')
      ).toBeInTheDocument()
    })
    expect(screen.queryByLabelText('Vorname')).not.toBeInTheDocument()
  })

  it('logs out and shows the login form when the backend rejects the token with a 401', async () => {
    setAuthSession('my-token', 'ada@example.com')
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json(
          { error_code: 'auth.token_revoked', message: 'Token has been revoked' },
          { status: 401 }
        )
      )
    )

    renderAt('/kunde/test-org/konto')

    expect(await screen.findByLabelText(/E-Mail-Adresse/i)).toBeInTheDocument()
    expect(getAuthSession().accessToken).toBeNull()
    expect(getAuthSession().email).toBeNull()
    expect(
      screen.queryByText('Etwas ist schiefgelaufen. Bitte versuche es später erneut.')
    ).not.toBeInTheDocument()
  })

  it('re-fetches the contact and renders the form when the retry button is used', async () => {
    setAuthSession('my-token')
    let attempt = 0
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () => {
        attempt += 1
        if (attempt === 1) {
          return HttpResponse.json(
            { error_code: 'internal_error', message: 'Server error' },
            { status: 500 }
          )
        }
        return HttpResponse.json({
          email: 'ada@example.com',
          first_name: 'Ada',
          last_name: 'Lovelace',
          street: 'Main St 1',
          city: 'Berlin',
          postal_code: '10115',
          pending_contact_change: null,
        })
      })
    )

    renderAt('/kunde/test-org/konto')

    const retryButton = await screen.findByRole('button', { name: 'Erneut versuchen' })
    fireEvent.click(retryButton)

    await waitFor(() => {
      expect(screen.getByLabelText('Vorname')).toHaveValue('Ada')
    })
    expect(
      screen.queryByText('Etwas ist schiefgelaufen. Bitte versuche es später erneut.')
    ).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Erneut versuchen' })).not.toBeInTheDocument()
    expect(attempt).toBe(2)
  })

  it('backfills the stored email from the contact response when none is stored yet', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          email: 'backfilled@example.com',
          first_name: null,
          last_name: null,
          street: null,
          city: null,
          postal_code: null,
          pending_contact_change: null,
        })
      )
    )

    renderAt('/kunde/test-org/konto')

    await waitFor(() => {
      expect(screen.getByText('backfilled@example.com')).toBeInTheDocument()
    })
    expect(getAuthSession().email).toBe('backfilled@example.com')
  })

  it('keeps the confirmed name in the header while the form holds an unsaved edit', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          email: 'ada@example.com',
          first_name: 'Ada',
          last_name: 'Lovelace',
          street: 'Main St 1',
          city: 'Berlin',
          postal_code: '10115',
          pending_contact_change: null,
        })
      )
    )

    renderAt('/kunde/test-org/konto')
    await waitFor(() => expect(screen.getByLabelText('Vorname')).toHaveValue('Ada'))

    fireEvent.change(screen.getByLabelText('Vorname'), { target: { value: 'Grace' } })

    // The header shows only organizer-confirmed values — a typed-but-unsent
    // edit must not read as if it had already been accepted.
    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
    expect(screen.queryByText('Grace Lovelace')).not.toBeInTheDocument()
  })

  it('shows the confirmed name, not the pending proposal, in the header', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          email: 'ada@example.com',
          first_name: 'Ada',
          last_name: 'Lovelace',
          street: 'Main St 1',
          city: 'Berlin',
          postal_code: '10115',
          pending_contact_change: {
            first_name: 'Grace',
            last_name: 'Hopper',
            street: 'Navy Yard 1',
            city: 'Arlington',
            postal_code: '22202',
            requested_at: '2026-08-31T12:00:00+00:00',
          },
        })
      )
    )

    renderAt('/kunde/test-org/konto')

    // The form edits the proposal ...
    await waitFor(() => expect(screen.getByLabelText('Vorname')).toHaveValue('Grace'))
    // ... while the header stays on what the organizer has actually confirmed.
    expect(screen.getByText('Ada Lovelace')).toBeInTheDocument()
    expect(screen.queryByText('Grace Hopper')).not.toBeInTheDocument()
  })

  it('shows the loading placeholder, not the form, while the initial contact GET is in flight', () => {
    setAuthSession('my-token')
    server.use(
      http.get(
        '*/api/public/customer-portal/account/contact/test-org',
        () => new Promise(() => {}) // never resolves — keeps the screen in the loading state
      )
    )

    renderAt('/kunde/test-org/konto')

    expect(screen.queryByLabelText('Vorname')).not.toBeInTheDocument()
  })

  it('shows the pending-review notice after a successful submit', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          first_name: null,
          last_name: null,
          street: null,
          city: null,
          postal_code: null,
          pending_contact_change: null,
        })
      ),
      http.put('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          first_name: null,
          last_name: null,
          street: null,
          city: null,
          postal_code: null,
          pending_contact_change: {
            first_name: 'Grace',
            last_name: 'Hopper',
            street: 'Navy Yard 1',
            city: 'Arlington',
            postal_code: '22202',
            requested_at: '2026-08-31T12:00:00+00:00',
          },
        })
      )
    )

    renderAt('/kunde/test-org/konto')
    await waitFor(() => expect(screen.getByLabelText('Vorname')).toBeInTheDocument())

    fireEvent.change(screen.getByLabelText('Vorname'), { target: { value: 'Grace' } })
    fireEvent.change(screen.getByLabelText('Nachname'), { target: { value: 'Hopper' } })
    fireEvent.change(screen.getByLabelText('Straße'), { target: { value: 'Navy Yard 1' } })
    fireEvent.change(screen.getByLabelText('Stadt'), { target: { value: 'Arlington' } })
    fireEvent.change(screen.getByLabelText('Postleitzahl'), { target: { value: '22202' } })
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }))

    await waitFor(() => {
      expect(
        screen.getByText('Deine Änderung wartet auf die Prüfung durch den Veranstalter.')
      ).toBeInTheDocument()
    })
    expect(screen.getByText('Deine Kontaktdaten wurden gespeichert.')).toBeInTheDocument()
  })

  it('re-syncs the form from the server response after a successful submit', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          email: 'ada@example.com',
          first_name: null,
          last_name: null,
          street: null,
          city: null,
          postal_code: null,
          pending_contact_change: null,
        })
      ),
      // The backend normalizes what it stores (here: trimmed values) — the
      // form must show what was actually staged, not the raw input.
      http.put('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          email: 'ada@example.com',
          first_name: null,
          last_name: null,
          street: null,
          city: null,
          postal_code: null,
          pending_contact_change: {
            first_name: 'Grace',
            last_name: 'Hopper',
            street: 'Navy Yard 1',
            city: 'Arlington',
            postal_code: '22202',
            requested_at: '2026-08-31T12:00:00+00:00',
          },
        })
      )
    )

    renderAt('/kunde/test-org/konto')
    await waitFor(() => expect(screen.getByLabelText('Vorname')).toBeInTheDocument())

    fireEvent.change(screen.getByLabelText('Vorname'), { target: { value: '  Grace  ' } })
    fireEvent.change(screen.getByLabelText('Nachname'), { target: { value: 'Hopper' } })
    fireEvent.change(screen.getByLabelText('Straße'), { target: { value: 'Navy Yard 1' } })
    fireEvent.change(screen.getByLabelText('Stadt'), { target: { value: 'Arlington' } })
    fireEvent.change(screen.getByLabelText('Postleitzahl'), { target: { value: '22202' } })
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }))

    await waitFor(() => {
      expect(screen.getByLabelText('Vorname')).toHaveValue('Grace')
    })
  })

  it('renders the notification-preferences section when logged in', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/contact/test-org', () =>
        HttpResponse.json({
          first_name: null,
          last_name: null,
          street: null,
          city: null,
          postal_code: null,
          pending_contact_change: null,
        })
      )
    )

    renderAt('/kunde/test-org/konto')

    expect(await screen.findByText('Benachrichtigungen')).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.getByRole('checkbox', { name: 'Benachrichtigung bei Gewinn' })).toBeChecked()
    })
    expect(
      screen.getByRole('checkbox', { name: 'Benachrichtigung bei neuem Türchen' })
    ).not.toBeChecked()
  })
})
