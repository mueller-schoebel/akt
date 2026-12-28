/**
 * DayCell Component
 * One advent day (1-24) in the {@link DayGrid}, rendered as a toggle button.
 */

import { useState, type FocusEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Button } from 'antd'
import * as styles from './DayCell.styles'

/** Props for {@link DayCell}. */
export interface DayCellProps {
  /** Day of the month (1-24). */
  day: number
  /** Whether this day is the active simulated day. */
  selected: boolean
  /** Whether this day is today's real calendar day. */
  isRealToday: boolean
  /** Whether this cell is the roving tab stop of the grid. */
  tabStop: boolean
  /** Disables the button (e.g. while saving). */
  disabled?: boolean
  /** Called with the day when the cell is activated. */
  onSelect: (day: number) => void
}

/**
 * Renders a single day button with aria-pressed and a descriptive label.
 * @param props - Component props.
 * @param props.day - Day of the month.
 * @param props.selected - Whether the day is selected.
 * @param props.isRealToday - Whether the day is the real current day.
 * @param props.tabStop - Whether the cell is the grid's tab stop.
 * @param props.disabled - Disables the button.
 * @param props.onSelect - Selection handler.
 * @returns The day button.
 */
export function DayCell({ day, selected, isRealToday, tabStop, disabled, onSelect }: DayCellProps) {
  const { t } = useTranslation('shared')
  const [keyboardFocus, setKeyboardFocus] = useState(false)

  /**
   * Shows the focus ring only for keyboard focus (:focus-visible).
   * @param event - The focus event.
   * @returns Nothing.
   */
  const handleFocus = (event: FocusEvent<HTMLElement>) =>
    setKeyboardFocus(event.currentTarget.matches(':focus-visible'))

  return (
    <Button
      type={selected ? 'primary' : 'default'}
      aria-pressed={selected}
      aria-label={t(
        isRealToday ? 'demoCalendarClock.grid.cellLabelToday' : 'demoCalendarClock.grid.cellLabel',
        { day }
      )}
      data-day={day}
      tabIndex={tabStop ? 0 : -1}
      disabled={disabled}
      style={{
        ...styles.cell,
        ...(isRealToday && !selected ? styles.realToday : {}),
        ...(keyboardFocus ? styles.focusRing : {}),
      }}
      onFocus={handleFocus}
      onBlur={() => setKeyboardFocus(false)}
      onClick={() => onSelect(day)}
    >
      {day}
    </Button>
  )
}

export default DayCell
