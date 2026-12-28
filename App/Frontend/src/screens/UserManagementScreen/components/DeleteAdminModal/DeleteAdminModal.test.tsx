import { describe, it, expect, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import i18n from '@shared/i18n/i18n'
import { adminTestUser } from '@/tests/staticAuthUsers'
import { DeleteAdminModal } from './DeleteAdminModal'

const t = i18n.t.bind(i18n)
const other = { ...adminTestUser, id: 99, username: 'otheradmin' }

describe('DeleteAdminModal', () => {
  it('names the admin and asks for the current password', () => {
    render(<DeleteAdminModal open user={other} onCancel={vi.fn()} onDelete={vi.fn()} t={t} />)

    expect(screen.getByText(/Der Administrator „otheradmin“ wird endgültig gelöscht/)).toBeInTheDocument()
    expect(screen.getByLabelText('Ihr aktuelles Passwort')).toBeInTheDocument()
  })

  it('does not delete without a password', async () => {
    const onDelete = vi.fn()
    render(<DeleteAdminModal open user={other} onCancel={vi.fn()} onDelete={onDelete} t={t} />)

    fireEvent.click(screen.getByRole('button', { name: /OK/ }))

    expect(await screen.findByText('Bitte geben Sie Ihr aktuelles Passwort ein.')).toBeInTheDocument()
    expect(onDelete).not.toHaveBeenCalled()
  })

  it('passes the entered password to onDelete', async () => {
    const onDelete = vi.fn().mockResolvedValue(undefined)
    render(<DeleteAdminModal open user={other} onCancel={vi.fn()} onDelete={onDelete} t={t} />)

    fireEvent.change(screen.getByLabelText('Ihr aktuelles Passwort'), { target: { value: 'AdminPass123!' } })
    fireEvent.click(screen.getByRole('button', { name: /OK/ }))

    await waitFor(() => expect(onDelete).toHaveBeenCalledWith('AdminPass123!'))
  })

  it('submits only once while the delete is pending', async () => {
    let finish: () => void = () => {}
    const onDelete = vi.fn(() => new Promise<void>((resolve) => (finish = resolve)))
    render(<DeleteAdminModal open user={other} onCancel={vi.fn()} onDelete={onDelete} t={t} />)

    fireEvent.change(screen.getByLabelText('Ihr aktuelles Passwort'), { target: { value: 'AdminPass123!' } })
    const ok = screen.getByRole('button', { name: /OK/ })
    fireEvent.click(ok)
    await waitFor(() => expect(onDelete).toHaveBeenCalledTimes(1))
    fireEvent.click(ok)
    fireEvent.click(ok)

    await waitFor(() => expect(ok).toHaveClass('ant-btn-loading'))
    expect(onDelete).toHaveBeenCalledTimes(1)
    finish()
  })
})
