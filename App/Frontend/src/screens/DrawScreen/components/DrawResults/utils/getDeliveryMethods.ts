import { DELIVERY_METHOD_SHIPPING, DELIVERY_METHOD_PICKUP } from '@shared/constants/app'
import type { DrawAssignment } from '@shared/types/draw'

/**
 * Builds the sorted, de-duplicated list of delivery methods in use — the
 * two defaults plus any custom method typed into an assignment's delivery
 * field (`handleUpdateAssignment` in `DrawResults` lets an admin add new
 * ones ad hoc).
 * @param assignments - The current draw's assignments, if any.
 * @returns Sorted delivery method names, always including the two defaults.
 */
export function getDeliveryMethods(assignments: DrawAssignment[] | undefined): string[] {
  const methods = new Set<string>([DELIVERY_METHOD_SHIPPING, DELIVERY_METHOD_PICKUP])
  assignments?.forEach((assignment) => {
    if (assignment.delivery_method) methods.add(assignment.delivery_method)
  })
  return Array.from(methods).sort()
}
