import { describe, it, expect, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import i18n from '@shared/i18n/i18n'
import { adminTestUser } from '@/tests/staticAuthUsers'
import { ResetPasswordModal } from './ResetPasswordModal'

const t = i18n.t.bind(i18n)
const SELF_HINT =
  'Ihr eigenes Passwort und Ihre eigene E-Mail-Adresse ändern Sie über „Mein Profil“ im Benutzermenü.'
const TOO_LONG =
  'Das Passwort ist zu lang: höchstens 72 Zeichen, Umlaute und Sonderzeichen wie ä oder € zählen doppelt bzw. dreifach.'

describe('ResetPasswordModal', () => {
  it('points to the profile dialog instead of resetting the own password', () => {
    render(
      <ResetPasswordModal open user={adminTestUser} currentUser={adminTestUser} onCancel={vi.fn()} onReset={vi.fn()} t={t} />
    )

    expect(screen.getByText(SELF_HINT)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /OK/ })).toBeDisabled()
  })

  it('shows no hint when resetting another user', () => {
    const other = { ...adminTestUser, id: 99, username: 'other', role: 'user' as const }
    render(<ResetPasswordModal open user={other} currentUser={adminTestUser} onCancel={vi.fn()} onReset={vi.fn()} t={t} />)

    expect(screen.queryByText(SELF_HINT)).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /OK/ })).toBeEnabled()
  })

  it('blocks a password over 72 bytes with a field error and does not reset', async () => {
    const other = { ...adminTestUser, id: 99, username: 'other', role: 'user' as const }
    const onReset = vi.fn()
    render(<ResetPasswordModal open user={other} currentUser={adminTestUser} onCancel={vi.fn()} onReset={onReset} t={t} />)

    // 4 + 69 ASCII bytes = 73 bytes, below 128 characters.
    fireEvent.change(screen.getByLabelText('Neues Passwort'), { target: { value: `Aa1!${'x'.repeat(69)}` } })
    fireEvent.click(screen.getByRole('button', { name: /OK/ }))

    expect(await screen.findByText(TOO_LONG)).toBeInTheDocument()
    expect(onReset).not.toHaveBeenCalled()
  })

  it('accepts a password of exactly 72 bytes', async () => {
    const other = { ...adminTestUser, id: 99, username: 'other', role: 'user' as const }
    const onReset = vi.fn()
    render(<ResetPasswordModal open user={other} currentUser={adminTestUser} onCancel={vi.fn()} onReset={onReset} t={t} />)

    const exact = `Aa1!${'x'.repeat(68)}`
    fireEvent.change(screen.getByLabelText('Neues Passwort'), { target: { value: exact } })
    fireEvent.change(screen.getByLabelText('Ihr aktuelles Passwort'), { target: { value: 'AdminPass123!' } })
    fireEvent.click(screen.getByRole('button', { name: /OK/ }))

    await waitFor(() => expect(onReset).toHaveBeenCalledWith({ password: exact, current_password: 'AdminPass123!' }))
    expect(screen.queryByText(TOO_LONG)).not.toBeInTheDocument()
  })

  it.each(['user', 'admin'] as const)('asks for the own current password when resetting a %s', async (role) => {
    const other = { ...adminTestUser, id: 99, username: 'other', role }
    const onReset = vi.fn()
    render(<ResetPasswordModal open user={other} currentUser={adminTestUser} onCancel={vi.fn()} onReset={onReset} t={t} />)

    expect(screen.getByText('Bestätigen Sie das Zurücksetzen mit Ihrem eigenen Passwort.')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Neues Passwort'), { target: { value: 'NewPassword123!' } })
    fireEvent.click(screen.getByRole('button', { name: /OK/ }))

    expect(await screen.findByText('Bitte geben Sie Ihr aktuelles Passwort ein.')).toBeInTheDocument()
    expect(onReset).not.toHaveBeenCalled()
  })
})
