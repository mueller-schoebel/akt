import { useMemo, useEffect } from 'react'
import type { DrawAssignment } from '@shared/types/draw'
import { useUrlState } from '@shared/hooks/useUrlState'
import { eventBus, EVENTS, consumePendingChangeRequestsView } from '@shared/utils'
import { oneOf } from '@shared/utils/urlState'

/** Change-request filter: every assignment, or only those with an open request (HAP-44). */
export type PendingFilter = 'alle' | 'offen'

/**
 * Custom hook to filter draw assignments by status, delivery method, and open change requests.
 *
 * Switches the change-request filter to "offen" when another screen (the
 * dashboard's pending-requests card) asks for that view.
 * @param assignments - The list of draw assignments.
 * @returns Filter states, the filtered list, and the number of open change requests.
 */
export function useDrawAssignmentsFilter(assignments: DrawAssignment[] | undefined) {
  const [filterStatus, setFilterStatus] = useUrlState<string>(
    'assignments.status',
    'alle',
    oneOf('offen', 'verteilt', 'problem')
  )
  // Delivery methods are the organisation's own categories, not data about a person.
  const [filterDelivery, setFilterDelivery] = useUrlState<string>(
    'assignments.delivery',
    'alle',
    (raw) => raw
  )
  const [filterPending, setFilterPending] = useUrlState<PendingFilter>(
    'assignments.pending',
    'alle',
    oneOf<PendingFilter>('offen')
  )

  // Consumed in an effect rather than a useState initializer: StrictMode
  // calls initializers twice and may keep the second (already-consumed) result.
  useEffect(() => {
    /** Switches to the open-requests filter if another screen requested that view. */
    const applyRequestedView = () => {
      if (consumePendingChangeRequestsView()) setFilterPending('offen')
    }
    applyRequestedView()
    return eventBus.on(EVENTS.SHOW_PENDING_CHANGE_REQUESTS, applyRequestedView)
  }, [setFilterPending])

  const pendingCount = useMemo(
    () => (assignments ?? []).filter((a) => a.pending_change_request).length,
    [assignments]
  )

  const filteredAssignments = useMemo(() => {
    if (!assignments) return []
    let filtered = assignments

    if (filterStatus !== 'alle') {
      filtered = filtered.filter((a) => a.status === filterStatus)
    }

    if (filterDelivery !== 'alle') {
      filtered = filtered.filter((a) => a.delivery_method === filterDelivery)
    }

    if (filterPending === 'offen') {
      filtered = filtered.filter((a) => a.pending_change_request)
    }

    return filtered
  }, [assignments, filterStatus, filterDelivery, filterPending])

  return {
    filterStatus,
    setFilterStatus,
    filterDelivery,
    setFilterDelivery,
    filterPending,
    setFilterPending,
    pendingCount,
    filteredAssignments,
  }
}

export default useDrawAssignmentsFilter
