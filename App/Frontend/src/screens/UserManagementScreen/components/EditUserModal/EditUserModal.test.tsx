import { describe, it, expect, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import i18n from '@shared/i18n/i18n'
import { adminTestUser } from '@/tests/staticAuthUsers'
import { EditUserModal } from './EditUserModal'

const t = i18n.t.bind(i18n)
const SELF_HINT =
  'Ihr eigenes Passwort und Ihre eigene E-Mail-Adresse ändern Sie über „Mein Profil“ im Benutzermenü.'

describe('EditUserModal', () => {
  it('points to the profile dialog when editing the own user', () => {
    render(<EditUserModal open user={adminTestUser} currentUser={adminTestUser} onCancel={vi.fn()} onEdit={vi.fn()} t={t} />)

    expect(screen.getByText(SELF_HINT)).toBeInTheDocument()
    expect(screen.getByLabelText('E-Mail-Adresse')).toBeDisabled()
  })

  it('shows no hint when editing another user', () => {
    const other = { ...adminTestUser, id: 99, username: 'other', role: 'user' as const }
    render(<EditUserModal open user={other} currentUser={adminTestUser} onCancel={vi.fn()} onEdit={vi.fn()} t={t} />)

    expect(screen.queryByText(SELF_HINT)).not.toBeInTheDocument()
  })

  it('asks for the current password when reactivating a deactivated admin (#991)', async () => {
    const dormant = { ...adminTestUser, id: 98, username: 'dormant', is_active: false }
    render(<EditUserModal open user={dormant} currentUser={adminTestUser} onCancel={vi.fn()} onEdit={vi.fn()} t={t} />)

    expect(screen.queryByLabelText('Ihr aktuelles Passwort')).toBeNull()
    fireEvent.click(screen.getByRole('switch'))

    expect(await screen.findByLabelText('Ihr aktuelles Passwort')).toBeInTheDocument()
  })

  it('explains the role and the active switch (AT-295)', () => {
    render(<EditUserModal open user={adminTestUser} currentUser={adminTestUser} onCancel={vi.fn()} onEdit={vi.fn()} t={t} />)

    expect(screen.getByText(/Admins haben immer alle Rechte/)).toBeInTheDocument()
    expect(screen.getByText(/wird sofort abgemeldet/)).toBeInTheDocument()
  })
})
