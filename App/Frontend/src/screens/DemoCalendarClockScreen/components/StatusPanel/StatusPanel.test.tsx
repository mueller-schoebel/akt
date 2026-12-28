import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { StatusPanel } from './StatusPanel'

const realDate = new Date(2026, 9, 19)

/**
 * Renders the panel with the i18n provider.
 * @param simulatedDate - Simulated date or null.
 * @param onReset - Reset handler.
 * @returns The render result.
 */
function renderPanel(simulatedDate: Date | null, onReset = vi.fn()) {
  return render(
    <I18nextProvider i18n={i18n}>
      <StatusPanel simulatedDate={simulatedDate} realDate={realDate} onReset={onReset} />
    </I18nextProvider>
  )
}

describe('StatusPanel', () => {
  it('shows simulated and real date side by side when a simulation is active', () => {
    renderPanel(new Date(2026, 11, 15))
    expect(screen.getByText('15. Dezember 2026')).toBeInTheDocument()
    expect(screen.getByText('19. Oktober 2026')).toBeInTheDocument()
    expect(screen.getByText('Simulation aktiv')).toBeInTheDocument()
  })

  it('shows the real-time state and disables reset without a simulation', () => {
    renderPanel(null)
    expect(screen.getByText('Es wird das echte Datum verwendet.')).toBeInTheDocument()
    expect(screen.getByText('Echtzeit')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Auf echtes Datum zurücksetzen' })).toBeDisabled()
  })

  it('always states that only the demo is affected', () => {
    renderPanel(null)
    expect(screen.getByText(/Betrifft nur diese Demo-Organisation/)).toBeInTheDocument()
  })

  it('calls onReset', () => {
    const onReset = vi.fn()
    renderPanel(new Date(2026, 11, 15), onReset)
    fireEvent.click(screen.getByRole('button', { name: 'Auf echtes Datum zurücksetzen' }))
    expect(onReset).toHaveBeenCalled()
  })
})
