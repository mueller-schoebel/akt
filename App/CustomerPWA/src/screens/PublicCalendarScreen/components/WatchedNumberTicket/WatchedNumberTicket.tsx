/**
 * WatchedNumberTicket Component
 *
 * A watched winning number, drawn as a raffle ticket stub: a fir spine
 * with a vertical caption, a perforation, and the number itself in
 * Fraunces with tabular figures so several tickets line up.
 *
 * It used to be a `border-radius: 999px` pill among other pills. The
 * number is the most personal thing in the app — it should look like
 * something you hold, not like a filter chip.
 */

import { X } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import * as styles from './WatchedNumberTicket.styles'

/** Props for {@link WatchedNumberTicket}. */
export interface WatchedNumberTicketProps {
  number: number
  onRemove: (number: number) => void
}

/**
 * Renders one watched winning number as a ticket stub with a remove action.
 * @param props - Component props.
 * @param props.number - The watched winning number.
 * @param props.onRemove - Called with the number when the remove button is pressed.
 * @returns The ticket markup.
 */
export function WatchedNumberTicket({ number, onRemove }: WatchedNumberTicketProps) {
  const { t } = useTranslation()

  return (
    <li data-testid={`watched-number-${number}`} style={styles.ticket}>
      <span style={styles.spine}>{t('watchlist.ticketCaption')}</span>
      <span style={styles.perforation} aria-hidden="true" />
      <span style={styles.number}>{number}</span>
      <button
        type="button"
        onClick={() => onRemove(number)}
        aria-label={t('watchlist.removeButton', { number })}
        style={styles.remove}
      >
        <X size={15} strokeWidth={2} aria-hidden="true" />
      </button>
    </li>
  )
}

export default WatchedNumberTicket
