/**
 * DoorGrid Component
 *
 * The Advent calendar's archive: every door of the year in an irregular
 * four-column grid (see `doorLayout.ts` for why it is irregular), with the
 * currently opened door's prizes shown in a modal right where the tap
 * happened.
 *
 * Today's door is highlighted here too, so the grid and the hero above it
 * always agree about which day it is. Which door is open is owned by the
 * screen rather than by this grid, so tapping the hero opens the very same
 * modal instead of a second, competing one.
 */

import { useTranslation } from 'react-i18next'
import type { PublicCalendarDoor } from '../../../../services/publicCalendarService'
import { Modal } from '../../../../components'
import { DoorTile } from '../DoorTile'
import * as styles from './DoorGrid.styles'

/** Props for {@link DoorGrid}. */
export interface DoorGridProps {
  doors: PublicCalendarDoor[]
  watchedNumbers: number[]
  todayDay: number | null
  openDay: number | null
  onOpenDayChange: (day: number | null) => void
}

/**
 * Renders the door archive and the currently opened door's prize detail.
 * @param props - Component props.
 * @param props.doors - All doors for the selected year, in day order.
 * @param props.watchedNumbers - The visitor's watched winning numbers.
 * @param props.todayDay - The most recently unlocked day, or `null` before the calendar starts.
 * @param props.openDay - The day whose detail modal is currently open, or `null`.
 * @param props.onOpenDayChange - Called with the day to open, or `null` to close.
 * @returns The door grid and (if a door is open) its detail modal.
 */
export function DoorGrid({
  doors,
  watchedNumbers,
  todayDay,
  openDay,
  onOpenDayChange,
}: DoorGridProps) {
  const { t } = useTranslation()
  const openDoor = doors.find((door) => door.day === openDay) ?? null

  const sortedPrizes = openDoor
    ? [...openDoor.prizes].sort((a, b) => {
        const aWatched = watchedNumbers.includes(a.winningNumber) ? 1 : 0
        const bWatched = watchedNumbers.includes(b.winningNumber) ? 1 : 0
        return bWatched - aWatched
      })
    : []

  return (
    <>
      <div style={styles.grid}>
        {doors.map((door) => (
          <DoorTile
            key={door.day}
            door={door}
            isToday={door.day === todayDay}
            hasWatchedWin={door.prizes.some((prize) =>
              watchedNumbers.includes(prize.winningNumber)
            )}
            winMarkerLabel={t('watchlist.wonMarker')}
            onOpen={(day) => onOpenDayChange(day === openDay ? null : day)}
          />
        ))}
      </div>

      {openDoor && (
        <Modal
          title={t('calendar.doorTitle', { day: openDoor.day })}
          onClose={() => onOpenDayChange(null)}
        >
          {openDoor.prizes.length === 0 ? (
            <span style={styles.doorEmpty}>{t('calendar.noPrizeYet')}</span>
          ) : (
            <ul style={styles.prizeList}>
              {sortedPrizes.map((prize, index) => {
                const isWatched = watchedNumbers.includes(prize.winningNumber)
                return (
                  <li
                    key={`${openDoor.day}-${index}`}
                    style={isWatched ? styles.prizeItemWatched : styles.prizeItem}
                  >
                    <span style={styles.prizeName}>
                      {prize.itemName}
                      {isWatched && (
                        <span
                          role="img"
                          aria-label={t('watchlist.wonMarker')}
                          style={styles.winDot}
                        />
                      )}
                    </span>
                    {prize.sponsorName && (
                      <span style={styles.prizeMeta}>
                        {t('calendar.sponsorLabel')}: {prize.sponsorName}
                      </span>
                    )}
                    <span style={styles.prizeMeta}>
                      {t('calendar.winningNumberLabel')}:{' '}
                      <span style={styles.winningNumber}>{prize.winningNumber}</span>
                    </span>
                  </li>
                )
              })}
            </ul>
          )}
        </Modal>
      )}
    </>
  )
}

export default DoorGrid
