/**
 * WatchedNumberForm tests.
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../../../i18n/i18n'
import { WatchedNumberForm } from './WatchedNumberForm'

function renderForm(onAdd: (n: number) => void) {
  return render(
    <I18nextProvider i18n={i18n}>
      <WatchedNumberForm onAdd={onAdd} />
    </I18nextProvider>
  )
}

describe('WatchedNumberForm', () => {
  it('calls onAdd with the entered number on submit', () => {
    const onAdd = vi.fn()
    renderForm(onAdd)

    fireEvent.change(screen.getByRole('spinbutton'), { target: { value: '42' } })
    fireEvent.click(screen.getByRole('button'))

    expect(onAdd).toHaveBeenCalledWith(42)
  })

  it('clears the input after a successful submit', () => {
    renderForm(vi.fn())

    const input = screen.getByRole('spinbutton') as HTMLInputElement
    fireEvent.change(input, { target: { value: '42' } })
    fireEvent.click(screen.getByRole('button'))

    expect(input.value).toBe('')
  })

  it('shows a translated error and does not call onAdd for invalid input', () => {
    const onAdd = vi.fn()
    renderForm(onAdd)

    fireEvent.change(screen.getByRole('spinbutton'), { target: { value: '-5' } })
    fireEvent.click(screen.getByRole('button'))

    expect(onAdd).not.toHaveBeenCalled()
    expect(screen.getByRole('alert')).toHaveTextContent('Bitte gib eine gültige Gewinnnummer ein.')
  })
})
