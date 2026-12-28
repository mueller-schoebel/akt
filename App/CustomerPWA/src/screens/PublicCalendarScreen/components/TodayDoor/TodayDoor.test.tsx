/**
 * TodayDoor tests.
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../../../i18n/i18n'
import type { PublicCalendarDoor } from '../../../../services/publicCalendarService'
import { TodayDoor } from './TodayDoor'

const door: PublicCalendarDoor = {
  day: 8,
  locked: false,
  prizes: [
    { sponsorName: 'Bäckerei Müller', itemName: 'Adventskranz', winningNumber: 7 },
    { sponsorName: 'Kellerei Ruff', itemName: 'Weinpaket', winningNumber: 42 },
  ],
}

function renderHero(
  props: Partial<React.ComponentProps<typeof TodayDoor>> = {}
) {
  const onOpen = vi.fn()
  render(
    <I18nextProvider i18n={i18n}>
      <TodayDoor door={door} watchedNumbers={[]} onOpen={onOpen} {...props} />
    </I18nextProvider>
  )
  return { onOpen }
}

describe('TodayDoor', () => {
  it("shows today's day number and prize count", () => {
    renderHero()

    expect(screen.getByTestId('today-door')).toHaveTextContent('8')
    expect(screen.getByText(/2 Preise/)).toBeInTheDocument()
  })

  it('shows a "starts soon" panel before any door has unlocked', () => {
    renderHero({ door: null })

    expect(screen.getByText('Der Kalender startet bald.')).toBeInTheDocument()
    expect(screen.queryByTestId('today-door')).not.toBeInTheDocument()
  })

  it('shows the loading animation while the hero is loading', () => {
    renderHero({ loading: true, door: null })

    expect(screen.getByTestId('today-door-loading')).toBeInTheDocument()
    expect(screen.getByText('Kalender wird geladen …')).toBeInTheDocument()
    expect(screen.getByTestId('loading-tree-svg')).toBeInTheDocument()
    expect(screen.queryByTestId('today-door')).not.toBeInTheDocument()
  })

  it('names the matching number when a watched number is drawn today', () => {
    renderHero({ watchedNumbers: [42] })

    expect(screen.getByText(/Nummer 42 ist dabei/)).toBeInTheDocument()
  })

  it('stays quiet when no watched number is drawn today', () => {
    renderHero({ watchedNumbers: [999] })

    expect(screen.queryByText(/ist dabei/)).not.toBeInTheDocument()
  })

  it("says nothing has been drawn when today's door is still empty", () => {
    renderHero({ door: { day: 8, locked: false, prizes: [] } })

    expect(screen.getByText('Noch nichts ausgelost')).toBeInTheDocument()
  })

  it('opens the door it represents when activated', () => {
    const { onOpen } = renderHero()

    fireEvent.click(screen.getByTestId('today-door'))

    expect(onOpen).toHaveBeenCalledWith(8)
  })
})
