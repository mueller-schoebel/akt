/**
 * Modal tests.
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../i18n/i18n'
import { Modal } from './Modal'

function renderModal(onClose: () => void) {
  return render(
    <I18nextProvider i18n={i18n}>
      <Modal title="Test Modal" onClose={onClose}>
        <p>Modal content</p>
      </Modal>
    </I18nextProvider>
  )
}

describe('Modal', () => {
  it('renders the title and children', () => {
    renderModal(vi.fn())

    expect(screen.getByRole('dialog', { name: 'Test Modal' })).toBeInTheDocument()
    expect(screen.getByText('Modal content')).toBeInTheDocument()
  })

  it('calls onClose when the close button is clicked', () => {
    const onClose = vi.fn()
    renderModal(onClose)

    fireEvent.click(screen.getByRole('button', { name: /schließen/i }))

    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('calls onClose when the backdrop is clicked, but not when the dialog itself is clicked', () => {
    const onClose = vi.fn()
    const { container } = renderModal(onClose)

    fireEvent.click(screen.getByRole('dialog'))
    expect(onClose).not.toHaveBeenCalled()

    fireEvent.click(container.firstChild as Element)
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('calls onClose on Escape', () => {
    const onClose = vi.fn()
    renderModal(onClose)

    fireEvent.keyDown(document, { key: 'Escape' })

    expect(onClose).toHaveBeenCalledTimes(1)
  })
})
