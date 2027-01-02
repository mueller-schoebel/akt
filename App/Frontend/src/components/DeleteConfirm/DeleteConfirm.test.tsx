import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { Button } from 'antd'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { DeleteConfirm } from './DeleteConfirm'
import type { DeleteConfirmProps } from './DeleteConfirm'

/**
 * Renders the confirmation around a delete button and opens it.
 * @param props - Prop overrides.
 * @returns The confirm callback.
 */
function openConfirm(props: Partial<DeleteConfirmProps> = {}) {
  const onConfirm = vi.fn()
  render(
    <I18nextProvider i18n={i18n}>
      <DeleteConfirm entity="Kunde" onConfirm={onConfirm} {...props}>
        <Button>open</Button>
      </DeleteConfirm>
    </I18nextProvider>
  )
  fireEvent.click(screen.getByRole('button', { name: 'open' }))
  return onConfirm
}

describe('DeleteConfirm', () => {
  it('names the record and the consequence', async () => {
    openConfirm({ name: 'Ada Lovelace', consequence: 'Alles weg.' })

    expect(await screen.findByText('Kunde „Ada Lovelace“ löschen?')).toBeInTheDocument()
    expect(screen.getByText('Alles weg.')).toBeInTheDocument()
  })

  it('warns that it cannot be undone when no consequence is given', async () => {
    openConfirm()

    expect(await screen.findByText('Kunde löschen?')).toBeInTheDocument()
    expect(screen.getByText('Das lässt sich nicht rückgängig machen.')).toBeInTheDocument()
  })

  it('does not allow confirming before the consequence is loaded', async () => {
    let resolve: (text: string) => void = () => {}
    const consequence = () => new Promise<string>((done) => (resolve = done))
    const onConfirm = openConfirm({ consequence })

    const yes = await screen.findByRole('button', { name: /Ja/ })
    expect(yes).toBeDisabled()

    resolve('Zwei Gewinne offen.')

    expect(await screen.findByText('Zwei Gewinne offen.')).toBeInTheDocument()
    await waitFor(() => expect(yes).toBeEnabled())
    fireEvent.click(yes)
    expect(onConfirm).toHaveBeenCalled()
  })
})
