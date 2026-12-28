/**
 * DoorTile Component
 *
 * One door in the calendar archive, in one of four states: closed, today,
 * opened, and opened-with-a-win. The states differ in material (raised
 * paper vs. fir fill vs. recessed) rather than in shades of grey, so they
 * are distinguishable without reading anything.
 *
 * A future door is *not* rendered greyed out. "Not yet" is not an error,
 * and a calendar with sixteen dead-looking tiles is not a calendar.
 */

import type { PublicCalendarDoor } from '../../../../services/publicCalendarService'
import { getDoorSpan, fitsContentSliver, buildContentSliver } from '../DoorGrid/doorLayout'
import * as styles from '../DoorGrid/DoorGrid.styles'

/** Props for {@link DoorTile}. */
export interface DoorTileProps {
  door: PublicCalendarDoor
  isToday: boolean
  hasWatchedWin: boolean
  winMarkerLabel: string
  onOpen: (day: number) => void
}

/**
 * Renders one calendar door as a tappable tile.
 * @param props - Component props.
 * @param props.door - The door to render.
 * @param props.isToday - Whether this is the most recently unlocked door.
 * @param props.hasWatchedWin - Whether one of its prizes matches a watched number.
 * @param props.winMarkerLabel - Accessible label for the brass win marker.
 * @param props.onOpen - Called with the day number when the tile is activated.
 * @returns The door tile markup.
 */
export function DoorTile({
  door,
  isToday,
  hasWatchedWin,
  winMarkerLabel,
  onOpen,
}: DoorTileProps) {
  const span = getDoorSpan(door.day)
  const tileStyle = door.locked
    ? styles.tileClosed
    : isToday
      ? styles.tileToday
      : styles.tileOpened

  const sliver =
    !door.locked && fitsContentSliver(door.day)
      ? buildContentSliver(door.prizes.map((prize) => prize.itemName))
      : null

  return (
    <button
      type="button"
      className="pwa-pressable"
      disabled={door.locked}
      aria-haspopup={door.locked ? undefined : 'dialog'}
      data-testid={`door-${door.day}`}
      onClick={() => onOpen(door.day)}
      style={{
        ...tileStyle,
        gridColumn: span.columns > 1 ? `span ${span.columns}` : undefined,
      }}
    >
      <span style={door.locked ? styles.foldEdge : isToday ? styles.foldEdgeToday : undefined} />
      {hasWatchedWin && (
        <span role="img" aria-label={winMarkerLabel} style={styles.winMarker} />
      )}
      <span>{door.day}</span>
      {sliver && <span style={styles.contentSliver}>{sliver}</span>}
    </button>
  )
}

export default DoorTile
