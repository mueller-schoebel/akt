import { describe, it, expect, vi } from 'vitest'
import { fireEvent, render, screen, act, waitFor } from '@testing-library/react'
import i18n from '@shared/i18n/i18n'
import { CreateUserModal } from './CreateUserModal'

const t = i18n.t.bind(i18n)
const TOO_LONG =
  'Das Passwort ist zu lang: höchstens 72 Zeichen, Umlaute und Sonderzeichen wie ä oder € zählen doppelt bzw. dreifach.'

describe('CreateUserModal', () => {
  it('blocks a password over 72 bytes with a field error and does not create the user', async () => {
    const onCreate = vi.fn()
    render(<CreateUserModal open onCancel={vi.fn()} onCreate={onCreate} t={t} />)

    // 4 + 69 ASCII bytes = 73 bytes, below 128 characters.
    fireEvent.change(screen.getByLabelText('Passwort'), { target: { value: `Aa1!${'x'.repeat(69)}` } })
    fireEvent.click(screen.getByRole('button', { name: /OK/ }))

    expect(await screen.findByText(TOO_LONG)).toBeInTheDocument()
    expect(onCreate).not.toHaveBeenCalled()
  })
})

describe('CreateUserModal double submit (#265)', () => {
  it('creates one user on a double click', async () => {
    const onCreate = vi.fn()
    render(<CreateUserModal open onCancel={vi.fn()} onCreate={onCreate} t={t} />)
    fireEvent.change(screen.getByLabelText('Benutzername'), { target: { value: 'bob' } })
    fireEvent.change(screen.getByLabelText('E-Mail-Adresse'), { target: { value: 'bob@example.com' } })
    fireEvent.change(screen.getByLabelText('Passwort'), { target: { value: 'Aa1!aaaaaaaaaa' } })
    const button = screen.getByRole('button', { name: /OK/ })

    onCreate.mockReturnValue(new Promise(() => {}))
    fireEvent.click(button)
    await waitFor(() => expect(onCreate).toHaveBeenCalled(), { timeout: 3000 })
    // The second click of a double click, while the first save is still open.
    fireEvent.click(button)
    await act(() => new Promise((resolve) => setTimeout(resolve, 100)))
    expect(onCreate).toHaveBeenCalledTimes(1)
  })
})
