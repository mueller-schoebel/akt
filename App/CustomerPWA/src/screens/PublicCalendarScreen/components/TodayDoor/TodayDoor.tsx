/**
 * TodayDoor Component
 *
 * The calendar's hero: today's door, large, at the top of the screen.
 *
 * This is the reason someone opens the app — "was my number drawn today?" —
 * and until this redesign it was invisible: today was just one of 24
 * identical grey squares. The archive grid below is secondary.
 *
 * "Today" is the highest unlocked door in the already-loaded calendar, not
 * `new Date()`. The backend folds the org's demo calendar clock into each
 * door's `locked` flag, so deriving the day from the data keeps the hero
 * correct for demo organizations too — and costs no extra request.
 */

import { useTranslation } from 'react-i18next'
import { Sparkles } from 'lucide-react'
import type { PublicCalendarDoor } from '../../../../services/publicCalendarService'
import { LoadingAnimation } from '../../../../components'
import * as styles from './TodayDoor.styles'

/** Props for {@link TodayDoor}. */
export interface TodayDoorProps {
  door: PublicCalendarDoor | null
  watchedNumbers: number[]
  onOpen: (day: number) => void
  loading?: boolean
}

/**
 * Renders today's door, a loading indicator, or a "not started yet" panel before the calendar opens.
 * @param props - Component props.
 * @param props.door - Today's door, or `null` when no door has unlocked yet.
 * @param props.watchedNumbers - The visitor's watched winning numbers.
 * @param props.onOpen - Called with the day number when the hero is activated.
 * @param props.loading - True while the calendar data is in-flight.
 * @returns The today-door markup.
 */
export function TodayDoor({ door, watchedNumbers, onOpen, loading }: TodayDoorProps) {
  const { t } = useTranslation()

  if (loading) {
    return (
      <div
        data-testid="today-door-loading"
        aria-busy="true"
        aria-live="polite"
        style={styles.heroLoading}
      >
        <span style={styles.fold} />
        <LoadingAnimation
          variant="onPrimary"
          size="large"
          label={t('calendar.loading')}
        />
      </div>
    )
  }

  if (!door) {
    return (
      <div style={styles.notStarted}>
        <span style={styles.notStartedText}>{t('calendar.notStartedYet')}</span>
      </div>
    )
  }

  const hit = door.prizes.find((prize) => watchedNumbers.includes(prize.winningNumber))

  return (
    <button
      type="button"
      className="pwa-pressable"
      aria-haspopup="dialog"
      data-testid="today-door"
      onClick={() => onOpen(door.day)}
      style={styles.hero}
    >
      <span style={styles.fold} />
      <span style={styles.label}>{t('calendar.todayLabel')}</span>
      <span style={styles.day}>{door.day}</span>
      <span style={styles.sub}>
        {door.prizes.length === 0
          ? t('calendar.noPrizeYet')
          : t('calendar.todayPrizeCount', { count: door.prizes.length })}
      </span>
      {hit && (
        <span style={styles.hit}>
          <Sparkles size={15} strokeWidth={2} aria-hidden="true" />
          {t('calendar.watchedHit', { number: hit.winningNumber })}
        </span>
      )}
    </button>
  )
}

export default TodayDoor
