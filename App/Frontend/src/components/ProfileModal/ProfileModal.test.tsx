import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { resetSession, seedRefreshSession } from '@/tests/sessionHelpers'
import { AuthProvider } from '@shared/context/AuthContext'
import { useAuth } from '@shared/hooks'
import { apiService } from '@shared/services/api/apiService'
import { getAccessToken } from '@shared/services/auth/tokenStoreService'
import i18n from '@shared/i18n/i18n'
import { ProfileModal } from './ProfileModal'

const orgUser = {
  id: 7,
  username: 'orgadmin',
  email: 'admin@example.com',
  role: 'admin',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  organization_id: 'org-1',
  permissions: [],
}

/**
 * Shows the session state so the test can tell that no logout happened.
 * @returns The session probe.
 */
function SessionProbe() {
  const { user } = useAuth()
  return <span data-testid="session">{user ? `${user.username}|${'email' in user ? user.email : ''}` : 'logged-out'}</span>
}

function renderModal(onClose = vi.fn()) {
  render(
    <App>
      <AuthProvider>
        <SessionProbe />
        <ProfileModal open onClose={onClose} />
      </AuthProvider>
    </App>
  )
  return onClose
}

const fill = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })
const save = () => fireEvent.click(screen.getByRole('button', { name: /Speichern/ }))

describe('ProfileModal', () => {
  let putBodies: Record<string, unknown>[]

  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    putBodies = []
    seedRefreshSession()
    server.use(
      http.post('*/api/auth/refresh', () => HttpResponse.json({ access_token: 'old-token' })),
      http.get('*/api/auth/profile', () => HttpResponse.json({ user: orgUser }))
    )
  })

  afterEach(() => {
    resetSession()
  })

  /** Waits until the silent session restore is done and the dialog shows the own email. */
  async function waitForDialog() {
    await waitFor(() => expect(screen.getByLabelText('E-Mail-Adresse')).toHaveValue('admin@example.com'))
  }

  it('changes the password and keeps the session alive with the re-issued token', async () => {
    let probeAuth: string | null = null
    server.use(
      http.put('*/api/auth/profile', async ({ request }) => {
        putBodies.push((await request.json()) as Record<string, unknown>)
        return HttpResponse.json({ message: 'Profile updated successfully', user: orgUser, access_token: 'rotated-token' })
      }),
      http.get('*/api/probe', ({ request }) => {
        probeAuth = request.headers.get('Authorization')
        return HttpResponse.json({ ok: true })
      })
    )
    const onClose = renderModal()
    await waitForDialog()

    fill('Neues Passwort', 'NewPass123!')
    fill('Neues Passwort wiederholen', 'NewPass123!')
    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    expect(await screen.findByText('Ihr Passwort wurde geändert. Andere Sitzungen wurden abgemeldet.')).toBeInTheDocument()
    expect(onClose).toHaveBeenCalled()
    // Only the changed field is sent, together with the current password.
    expect(putBodies).toEqual([{ current_password: 'OldPass123!', password: 'NewPass123!' }])
    expect(getAccessToken()).toBe('rotated-token')
    expect(screen.getByTestId('session')).toHaveTextContent('orgadmin|admin@example.com')

    await apiService.get('/api/probe')
    expect(probeAuth).toBe('Bearer rotated-token')
  })

  it('changes only the email and applies the returned profile', async () => {
    server.use(
      http.put('*/api/auth/profile', async ({ request }) => {
        putBodies.push((await request.json()) as Record<string, unknown>)
        return HttpResponse.json({ message: 'ok', user: { ...orgUser, email: 'new@example.com' } })
      })
    )
    renderModal()
    await waitForDialog()

    fill('E-Mail-Adresse', ' new@example.com ')
    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    expect(await screen.findByText('Ihre E-Mail-Adresse wurde geändert.')).toBeInTheDocument()
    expect(putBodies).toEqual([{ current_password: 'OldPass123!', email: 'new@example.com' }])
    expect(getAccessToken()).toBe('old-token')
    expect(screen.getByTestId('session')).toHaveTextContent('orgadmin|new@example.com')
  })

  it.each([
    { code: 'auth.reauth_invalid', status: 403, text: 'Das aktuelle Passwort ist falsch.' },
    { code: 'auth.reauth_required', status: 400, text: 'Bitte bestätigen Sie diese Aktion mit Ihrem aktuellen Passwort.' },
  ])('shows a field error and clears the field when the current password is refused ($code)', async ({ code, status, text }) => {
    let refreshCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        return HttpResponse.json({ access_token: 'old-token' })
      }),
      http.put('*/api/auth/profile', () =>
        HttpResponse.json({ error: 'Current password refused', error_code: code }, { status })
      )
    )
    renderModal()
    await waitForDialog()
    const refreshesBeforeSubmit = refreshCalls

    fill('E-Mail-Adresse', 'new@example.com')
    fill('Ihr aktuelles Passwort', 'WrongPass1!')
    save()

    const fieldError = await screen.findByText(text)
    expect(fieldError.closest('.ant-form-item')).not.toBeNull()
    expect(screen.getByLabelText('Ihr aktuelles Passwort')).toHaveValue('')
    // A wrong password is not a dead session: no refresh, no logout.
    expect(refreshCalls).toBe(refreshesBeforeSubmit)
    expect(screen.getByTestId('session')).toHaveTextContent('orgadmin')
  })

  it('shows the translated rate-limit message on 429', async () => {
    server.use(
      http.put('*/api/auth/profile', () =>
        HttpResponse.json({ error: 'Too many attempts', error_code: 'auth.rate_limited' }, { status: 429 })
      )
    )
    renderModal()
    await waitForDialog()

    fill('E-Mail-Adresse', 'new@example.com')
    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    expect(
      await screen.findByText('Zu viele Versuche. Bitte warten Sie einige Minuten und versuchen Sie es dann erneut.')
    ).toBeInTheDocument()
    expect(screen.queryByText('Too many attempts')).not.toBeInTheDocument()
  })

  it('blocks a weak new password before sending anything', async () => {
    server.use(
      http.put('*/api/auth/profile', async ({ request }) => {
        putBodies.push((await request.json()) as Record<string, unknown>)
        return HttpResponse.json({ message: 'ok', user: orgUser })
      })
    )
    renderModal()
    await waitForDialog()

    // `~` is no special character for the backend's password rule.
    fill('Neues Passwort', 'NewPass123~')
    fill('Neues Passwort wiederholen', 'NewPass123~')
    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    expect(
      await screen.findByText(
        'Das Passwort muss mindestens 8 Zeichen und höchstens 72 Bytes lang sein und Groß- und Kleinbuchstaben, eine Ziffer und ein Sonderzeichen enthalten.'
      )
    ).toBeInTheDocument()
    expect(putBodies).toEqual([])
  })

  it('blocks a new password over 72 bytes with a field error before sending anything', async () => {
    server.use(
      http.put('*/api/auth/profile', async ({ request }) => {
        putBodies.push((await request.json()) as Record<string, unknown>)
        return HttpResponse.json({ message: 'ok', user: orgUser })
      })
    )
    renderModal()
    await waitForDialog()

    // 4 + 69 ASCII bytes = 73 bytes: within 128 characters, over bcrypt's 72-byte limit.
    const tooLong = `Aa1!${'x'.repeat(69)}`
    fill('Neues Passwort', tooLong)
    fill('Neues Passwort wiederholen', tooLong)
    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    expect(
      await screen.findByText(
        'Das Passwort ist zu lang: höchstens 72 Zeichen, Umlaute und Sonderzeichen wie ä oder € zählen doppelt bzw. dreifach.'
      )
    ).toBeInTheDocument()
    expect(putBodies).toEqual([])
  })

  it('shows the too-long message as a field error when the server rejects the password (user.password_too_long)', async () => {
    server.use(
      http.put('*/api/auth/profile', () =>
        HttpResponse.json(
          { error: 'Password must not exceed 72 bytes', error_code: 'user.password_too_long' },
          { status: 400 }
        )
      )
    )
    renderModal()
    await waitForDialog()

    fill('Neues Passwort', 'NewPass123!')
    fill('Neues Passwort wiederholen', 'NewPass123!')
    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    const fieldError = await screen.findByText(
      'Das Passwort ist zu lang: höchstens 72 Zeichen, Umlaute und Sonderzeichen wie ä oder € zählen doppelt bzw. dreifach.'
    )
    // A field error sits inside its form item; a generic toast would not.
    expect(fieldError.closest('.ant-form-item')).not.toBeNull()
    expect(screen.queryByText(/must not exceed 72 bytes/)).not.toBeInTheDocument()
    expect(getAccessToken()).toBe('old-token')
  })

  it('shows the password rules when the server rejects the password strength (user.password_too_weak)', async () => {
    server.use(
      http.put('*/api/auth/profile', () =>
        HttpResponse.json(
          { error: 'Password must contain at least one special character', error_code: 'user.password_too_weak' },
          { status: 400 }
        )
      )
    )
    renderModal()
    await waitForDialog()

    fill('Neues Passwort', 'NewPass123!')
    fill('Neues Passwort wiederholen', 'NewPass123!')
    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    expect(
      await screen.findByText(
        'Das Passwort muss mindestens 8 Zeichen und höchstens 72 Bytes lang sein und Groß- und Kleinbuchstaben, eine Ziffer und ein Sonderzeichen enthalten.'
      )
    ).toBeInTheDocument()
    expect(screen.queryByText(/at least one special character/)).not.toBeInTheDocument()
    expect(getAccessToken()).toBe('old-token')
  })

  it('shows an email error, not a password error, for an invalid email sent with a new password', async () => {
    server.use(
      http.put('*/api/auth/profile', () =>
        HttpResponse.json({ error: 'Invalid email: ...', error_code: 'user.email_invalid' }, { status: 400 })
      )
    )
    renderModal()
    await waitForDialog()

    // Passes the client's email check, rejected by the server's stricter one.
    fill('E-Mail-Adresse', 'new@example.invalid')
    fill('Neues Passwort', 'NewPass123!')
    fill('Neues Passwort wiederholen', 'NewPass123!')
    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    expect(await screen.findByText('Bitte geben Sie eine gültige E-Mail-Adresse ein.')).toBeInTheDocument()
    expect(
      screen.queryByText(
        'Das Passwort muss mindestens 8 Zeichen und höchstens 72 Bytes lang sein und Groß- und Kleinbuchstaben, eine Ziffer und ein Sonderzeichen enthalten.'
      )
    ).not.toBeInTheDocument()
    expect(screen.queryByText(/Invalid email/)).not.toBeInTheDocument()
  })

  it('shows the translated message when the email is taken (409 user.email_exists)', async () => {
    server.use(
      http.put('*/api/auth/profile', () =>
        HttpResponse.json({ error: 'Email address already exists', error_code: 'user.email_exists' }, { status: 409 })
      )
    )
    renderModal()
    await waitForDialog()

    fill('E-Mail-Adresse', 'taken@example.com')
    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    expect(await screen.findByText('Diese E-Mail-Adresse existiert bereits.')).toBeInTheDocument()
    expect(screen.queryByText('Email address already exists')).not.toBeInTheDocument()
  })

  it('falls back to the translated server-error text on a 5xx', async () => {
    server.use(
      http.put('*/api/auth/profile', () =>
        HttpResponse.json({ error: 'Failed to update user: boom' }, { status: 500 })
      )
    )
    renderModal()
    await waitForDialog()

    fill('E-Mail-Adresse', 'new@example.com')
    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    expect(await screen.findByText(i18n.t('errors.server_error'))).toBeInTheDocument()
    expect(screen.queryByText(/boom/)).not.toBeInTheDocument()
  })

  it('renews the session via the refresh cookie if a password change returns no access token', async () => {
    server.use(
      http.post('*/api/auth/refresh', () => HttpResponse.json({ access_token: 'refreshed-token' })),
      http.put('*/api/auth/profile', () => HttpResponse.json({ message: 'ok', user: orgUser }))
    )
    renderModal()
    await waitForDialog()

    fill('Neues Passwort', 'NewPass123!')
    fill('Neues Passwort wiederholen', 'NewPass123!')
    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    expect(await screen.findByText('Ihr Passwort wurde geändert. Andere Sitzungen wurden abgemeldet.')).toBeInTheDocument()
    expect(getAccessToken()).toBe('refreshed-token')
    expect(screen.getByTestId('session')).toHaveTextContent('orgadmin')
  })

  it('requires the current password and a matching confirmation', async () => {
    renderModal()
    await waitForDialog()

    fill('Neues Passwort', 'NewPass123!')
    fill('Neues Passwort wiederholen', 'Other123!')
    save()

    expect(await screen.findByText('Die Passwörter stimmen nicht überein.')).toBeInTheDocument()
    expect(screen.getByText('Bitte geben Sie Ihr aktuelles Passwort ein.')).toBeInTheDocument()
    expect(screen.getByText('Bestätigen Sie jede Änderung mit Ihrem aktuellen Passwort.')).toBeInTheDocument()
  })

  it('sends nothing when neither email nor password changed', async () => {
    server.use(
      http.put('*/api/auth/profile', async ({ request }) => {
        putBodies.push((await request.json()) as Record<string, unknown>)
        return HttpResponse.json({ message: 'ok', user: orgUser })
      })
    )
    renderModal()
    await waitForDialog()

    fill('Ihr aktuelles Passwort', 'OldPass123!')
    save()

    expect(
      await screen.findByText('Sie haben weder die E-Mail-Adresse noch das Passwort geändert.')
    ).toBeInTheDocument()
    expect(putBodies).toEqual([])
  })
})
