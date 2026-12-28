import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { DayCell } from './DayCell'

const baseProps = { day: 5, selected: false, isRealToday: false, tabStop: false, onSelect: vi.fn() }

/**
 * Renders a DayCell with the i18n provider.
 * @param props - Props overriding the defaults.
 * @returns The render result.
 */
function renderCell(props: Partial<Parameters<typeof DayCell>[0]> = {}) {
  return render(
    <I18nextProvider i18n={i18n}>
      <DayCell {...baseProps} {...props} />
    </I18nextProvider>
  )
}

describe('DayCell', () => {
  it('exposes day label and pressed state', () => {
    renderCell({ selected: true })
    expect(screen.getByRole('button', { name: '5. Dezember' })).toHaveAttribute(
      'aria-pressed',
      'true'
    )
  })

  it('adds the real-date wording to the label', () => {
    renderCell({ isRealToday: true })
    expect(
      screen.getByRole('button', { name: '5. Dezember, heutiges echtes Datum' })
    ).toBeInTheDocument()
  })

  it('only the tab stop is reachable by Tab', () => {
    const { unmount } = renderCell({ tabStop: true })
    expect(screen.getByRole('button')).toHaveAttribute('tabindex', '0')
    unmount()
    renderCell({ tabStop: false })
    expect(screen.getByRole('button')).toHaveAttribute('tabindex', '-1')
  })

  it('calls onSelect with the day', () => {
    const onSelect = vi.fn()
    renderCell({ onSelect })
    fireEvent.click(screen.getByRole('button'))
    expect(onSelect).toHaveBeenCalledWith(5)
  })
})
