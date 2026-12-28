/**
 * DoorGrid tests.
 *
 * Which door is open is owned by the screen, so these render the grid
 * inside a tiny stateful harness that mirrors what PublicCalendarScreen does.
 *
 * The win marker is asserted via its accessible label rather than a glyph:
 * it used to be a 🎁 emoji and is now a brass dot, and the thing worth
 * testing is that a watched win is announced, not which character draws it.
 */

import { useState } from 'react'
import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent, within } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../../../i18n/i18n'
import type { PublicCalendarDoor } from '../../../../services/publicCalendarService'
import { DoorGrid } from './DoorGrid'

const WIN_MARKER = 'Dein beobachteter Gewinn'

function Harness({
  doors,
  watchedNumbers,
  todayDay,
}: {
  doors: PublicCalendarDoor[]
  watchedNumbers: number[]
  todayDay: number | null
}) {
  const [openDay, setOpenDay] = useState<number | null>(null)
  return (
    <DoorGrid
      doors={doors}
      watchedNumbers={watchedNumbers}
      todayDay={todayDay}
      openDay={openDay}
      onOpenDayChange={setOpenDay}
    />
  )
}

function renderGrid(
  doors: PublicCalendarDoor[],
  watchedNumbers: number[] = [],
  todayDay: number | null = 3
) {
  return render(
    <I18nextProvider i18n={i18n}>
      <Harness doors={doors} watchedNumbers={watchedNumbers} todayDay={todayDay} />
    </I18nextProvider>
  )
}

const doors: PublicCalendarDoor[] = [
  {
    day: 1,
    locked: false,
    prizes: [
      { sponsorName: 'Bäckerei Müller', itemName: 'Adventskranz', winningNumber: 7 },
      { sponsorName: 'Buchhandlung Schmidt', itemName: 'Gutschein', winningNumber: 8 },
    ],
  },
  { day: 2, locked: true, prizes: [] },
  { day: 3, locked: false, prizes: [] },
]

describe('DoorGrid', () => {
  it('renders one tile per door and disables locked ones', () => {
    renderGrid(doors)

    expect(screen.getByTestId('door-1')).toBeEnabled()
    expect(screen.getByTestId('door-2')).toBeDisabled()
    expect(screen.getByTestId('door-3')).toBeEnabled()
  })

  it('shows no modal until a door is tapped', () => {
    renderGrid(doors)

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it("opens a modal titled with the day number, showing that door's prizes", () => {
    renderGrid(doors)

    fireEvent.click(screen.getByTestId('door-1'))

    expect(screen.getByRole('dialog', { name: 'Türchen 1' })).toBeInTheDocument()
    expect(screen.getByText(/Adventskranz/)).toBeInTheDocument()
    expect(screen.getByText(/Gutschein/)).toBeInTheDocument()
  })

  it('closes the modal via its close button', () => {
    renderGrid(doors)

    fireEvent.click(screen.getByTestId('door-1'))
    fireEvent.click(screen.getByRole('button', { name: /schließen/i }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('shows the empty state for an unlocked door with no drawn prize yet', () => {
    renderGrid(doors)

    fireEvent.click(screen.getByTestId('door-3'))
    expect(screen.getByText('Noch nichts ausgelost')).toBeInTheDocument()
  })

  it('marks a tile whose prizes include a watched winning number', () => {
    renderGrid(doors, [8])

    expect(within(screen.getByTestId('door-1')).getByRole('img', { name: WIN_MARKER })).toBeInTheDocument()
    expect(within(screen.getByTestId('door-3')).queryByRole('img', { name: WIN_MARKER })).toBeNull()
  })

  it('lists the watched prize first and marks it when a door is opened', () => {
    renderGrid(doors, [8])

    fireEvent.click(screen.getByTestId('door-1'))

    const items = screen.getAllByRole('listitem')
    expect(items[0]).toHaveTextContent('Gutschein')
    expect(within(items[0]).getByRole('img', { name: WIN_MARKER })).toBeInTheDocument()
    expect(items[1]).toHaveTextContent('Adventskranz')
    expect(within(items[1]).queryByRole('img', { name: WIN_MARKER })).toBeNull()
  })

  it('shows a content sliver only on opened doors wide enough to carry text', () => {
    // Day 2 spans two columns (see doorLayout.ts); day 1 is a single cell.
    const wideDoors: PublicCalendarDoor[] = [
      { ...doors[0] },
      {
        day: 2,
        locked: false,
        prizes: [{ sponsorName: 'Kellerei Ruff', itemName: 'Weinpaket', winningNumber: 9 }],
      },
    ]
    renderGrid(wideDoors, [], 2)

    expect(screen.getByTestId('door-2')).toHaveTextContent('Weinpaket')
    expect(screen.getByTestId('door-1')).not.toHaveTextContent('Adventskranz')
  })
})
