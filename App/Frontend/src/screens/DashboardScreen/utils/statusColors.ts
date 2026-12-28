/**
 * Delivery-status colours shared by the dashboard charts (#1098).
 *
 * Each status is a fixed real-world state (pending/complete/blocked), so it
 * gets a reserved status token keyed by name — never a colour assigned by
 * rank/order, which would repaint bars if a status disappears from the data.
 * The tokens follow the active light/dark palette.
 */
import { theme } from '@shared/styles'
import type { AssignmentStatus } from '@shared/types'

const { colors } = theme

/** Every assignment status in workflow order (stack order bottom to top). */
export const ASSIGNMENT_STATUSES: readonly AssignmentStatus[] = ['offen', 'verteilt', 'problem']

/** Fill colour per assignment status. */
export const STATUS_COLORS: Record<AssignmentStatus, string> = {
  offen: colors.warning,
  verteilt: colors.success,
  problem: colors.error,
}

/** Fill for a status the frontend does not know (legacy or future value). */
export const UNKNOWN_STATUS_COLOR = colors.info
