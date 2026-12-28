import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { DayGrid } from './DayGrid'

/**
 * Renders the grid with the i18n provider.
 * @param props - Grid props.
 * @param props.selectedDay - Selected day.
 * @param props.realDay - Real day.
 * @param props.onSelect - Selection handler.
 * @returns The render result.
 */
function renderGrid({
  selectedDay = null,
  realDay = null,
  onSelect = vi.fn(),
}: { selectedDay?: number | null; realDay?: number | null; onSelect?: (d: number) => void } = {}) {
  return render(
    <I18nextProvider i18n={i18n}>
      <DayGrid selectedDay={selectedDay} realDay={realDay} onSelect={onSelect} />
    </I18nextProvider>
  )
}

describe('DayGrid', () => {
  it('renders 24 day buttons in a labelled group', () => {
    renderGrid()
    expect(screen.getByRole('group', { name: 'Adventstag wählen' })).toBeInTheDocument()
    expect(screen.getAllByRole('button')).toHaveLength(24)
  })

  it('marks only the selected day as pressed', () => {
    renderGrid({ selectedDay: 12 })
    expect(screen.getAllByRole('button', { pressed: true })).toHaveLength(1)
    expect(screen.getByRole('button', { name: '12. Dezember' })).toHaveAttribute(
      'aria-pressed',
      'true'
    )
  })

  it('starts the tab stop on the selected day, else day 1', () => {
    const { unmount } = renderGrid({ selectedDay: 12 })
    expect(screen.getByRole('button', { name: '12. Dezember' })).toHaveAttribute('tabindex', '0')
    unmount()
    renderGrid()
    expect(screen.getByRole('button', { name: '1. Dezember' })).toHaveAttribute('tabindex', '0')
  })

  it('moves focus with arrow keys, clamped to 1-24', () => {
    renderGrid({ selectedDay: 1 })
    const first = screen.getByRole('button', { name: '1. Dezember' })
    first.focus()
    fireEvent.keyDown(first, { key: 'ArrowRight' })
    expect(screen.getByRole('button', { name: '2. Dezember' })).toHaveFocus()
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'ArrowDown' })
    expect(screen.getByRole('button', { name: '8. Dezember' })).toHaveFocus()
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'End' })
    expect(screen.getByRole('button', { name: '24. Dezember' })).toHaveFocus()
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'ArrowRight' })
    expect(screen.getByRole('button', { name: '24. Dezember' })).toHaveFocus()
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'Home' })
    expect(screen.getByRole('button', { name: '1. Dezember' })).toHaveFocus()
  })

  it('reports the clicked day', () => {
    const onSelect = vi.fn()
    renderGrid({ onSelect })
    fireEvent.click(screen.getByRole('button', { name: '9. Dezember' }))
    expect(onSelect).toHaveBeenCalledWith(9)
  })
})
