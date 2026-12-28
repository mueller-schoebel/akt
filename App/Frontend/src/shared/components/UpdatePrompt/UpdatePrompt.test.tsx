import { fireEvent, render, screen } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { describe, expect, it, vi } from 'vitest'
import i18n from '@shared/i18n/i18n'
import { UpdatePrompt } from './UpdatePrompt'

const applyUpdate = vi.fn()
const state = { updateAvailable: false }
vi.mock('@shared/hooks/useServiceWorkerUpdate', () => ({
  useServiceWorkerUpdate: () => ({ updateAvailable: state.updateAvailable, applyUpdate }),
}))

/**
 * Renders the prompt with the real i18n instance.
 * @returns The render result.
 */
const renderPrompt = () =>
  render(
    <I18nextProvider i18n={i18n}>
      <UpdatePrompt />
    </I18nextProvider>
  )

describe('UpdatePrompt (AT-287)', () => {
  it('renders nothing while no update waits', () => {
    state.updateAvailable = false
    const { container } = renderPrompt()
    expect(container).toBeEmptyDOMElement()
  })

  it('shows the notice and reloads only when the user clicks', async () => {
    await i18n.changeLanguage('de')
    state.updateAvailable = true
    renderPrompt()
    expect(screen.getByText('Neue Version verfügbar')).toBeInTheDocument()
    expect(applyUpdate).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Neu laden' }))
    expect(applyUpdate).toHaveBeenCalledTimes(1)
  })

  it('can be dismissed without reloading', async () => {
    await i18n.changeLanguage('de')
    state.updateAvailable = true
    applyUpdate.mockClear()
    renderPrompt()
    fireEvent.click(screen.getByRole('button', { name: /close/i }))
    expect(screen.queryByText('Neue Version verfügbar')).not.toBeInTheDocument()
    expect(applyUpdate).not.toHaveBeenCalled()
  })
})
