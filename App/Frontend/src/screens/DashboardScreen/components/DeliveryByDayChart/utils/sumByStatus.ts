/**
 * Totals of the delivery chart, used for its text alternative and table footer (#1098).
 */
import type { AssignmentStatus, DeliveryDay } from '@shared/types'
import { ASSIGNMENT_STATUSES } from '../../../utils'

/**
 * Sums each status's units over all door days.
 * @param days - Units per door day and status.
 * @returns Units per status over all days.
 */
export function sumByStatus(days: readonly DeliveryDay[]): Record<AssignmentStatus, number> {
  const totals = { offen: 0, verteilt: 0, problem: 0 }
  for (const day of days) {
    for (const status of ASSIGNMENT_STATUSES) {
      totals[status] += day[status]
    }
  }
  return totals
}

/**
 * Whether a door day has any unit with a winner.
 * @param day - Units of one door day by status.
 * @returns True if at least one status has units.
 */
export function hasUnits(day: DeliveryDay): boolean {
  return ASSIGNMENT_STATUSES.some((status) => day[status] > 0)
}
