/**
 * DayGrid Component
 * Advent grid (days 1-24) with a roving tab stop and arrow-key navigation.
 */

import { useRef, useState, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { DayCell } from '../DayCell'
import * as styles from './DayGrid.styles'

const FIRST_DAY = 1
const LAST_DAY = 24
const DAYS = Array.from({ length: LAST_DAY }, (_, index) => index + FIRST_DAY)

/** Props for {@link DayGrid}. */
export interface DayGridProps {
  /** The active simulated day, or null when the real date is used. */
  selectedDay: number | null
  /** Today's real day in the simulated month, or null when it is not a grid day. */
  realDay: number | null
  /** Disables all cells (e.g. while saving). */
  disabled?: boolean
  /** Called with the day when a cell is activated. */
  onSelect: (day: number) => void
}

/**
 * Computes the target day of a navigation key.
 * @param key - The pressed key.
 * @param day - The currently focused day.
 * @returns The day to focus, or null if the key is not a navigation key.
 */
function targetDay(key: string, day: number): number | null {
  const offsets: Record<string, number> = {
    ArrowLeft: -1,
    ArrowRight: 1,
    ArrowUp: -styles.GRID_COLUMNS,
    ArrowDown: styles.GRID_COLUMNS,
  }
  if (key === 'Home') return FIRST_DAY
  if (key === 'End') return LAST_DAY
  if (!(key in offsets)) return null
  return Math.min(LAST_DAY, Math.max(FIRST_DAY, day + offsets[key]))
}

/**
 * Renders the 24 day buttons and moves focus with the arrow keys.
 * @param props - Component props.
 * @param props.selectedDay - Active simulated day.
 * @param props.realDay - Real current day, if inside the grid.
 * @param props.disabled - Disables all cells.
 * @param props.onSelect - Selection handler.
 * @returns The day grid.
 */
export function DayGrid({ selectedDay, realDay, disabled, onSelect }: DayGridProps) {
  const { t } = useTranslation('shared')
  const gridRef = useRef<HTMLDivElement>(null)
  const [focusDay, setFocusDay] = useState<number | null>(null)
  const tabStopDay = focusDay ?? selectedDay ?? realDay ?? FIRST_DAY

  /**
   * Moves focus to the day targeted by an arrow/Home/End key.
   * @param event - The keydown event bubbling from a cell.
   */
  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const current = Number((event.target as HTMLElement).dataset.day)
    const next = targetDay(event.key, current)
    if (!current || next === null) return
    event.preventDefault()
    setFocusDay(next)
    gridRef.current?.querySelector<HTMLElement>(`[data-day="${next}"]`)?.focus()
  }

  return (
    <div
      ref={gridRef}
      role="group"
      aria-label={t('demoCalendarClock.grid.label')}
      style={styles.grid}
      onKeyDown={handleKeyDown}
    >
      {DAYS.map((day) => (
        <DayCell
          key={day}
          day={day}
          selected={day === selectedDay}
          isRealToday={day === realDay}
          tabStop={day === tabStopDay}
          disabled={disabled}
          onSelect={onSelect}
        />
      ))}
    </div>
  )
}

export default DayGrid
