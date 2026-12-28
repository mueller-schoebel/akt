/**
 * useDrawAssignmentsFilter.test.ts
 * Tests for the change-request filter and dashboard deep-link (HAP-44)
 */

import { describe, it, expect } from 'vitest'
import { act, renderHook } from '@testing-library/react'
import type { DrawAssignment } from '@shared/types/draw'
import { requestPendingChangeRequestsView } from '@shared/utils'
import { useDrawAssignmentsFilter } from './useDrawAssignmentsFilter'

const make = (id: number, pending: boolean): DrawAssignment => ({
  id,
  item_id: 1,
  item_name: 'Item',
  item_value: null,
  winning_number: id,
  customer_id: null,
  customer_name: null,
  customer_address: null,
  day: 1,
  notes: null,
  status: 'problem',
  delivery_method: 'Versand',
  pending_change_request: pending
    ? { delivery_method: 'Abholung', street: null, city: null, postal_code: null, requested_at: '' }
    : null,
  address_snapshot: null,
})

const assignments = [make(1, true), make(2, false), make(3, true)]

describe('useDrawAssignmentsFilter', () => {
  it('counts open change requests and filters to them', () => {
    const { result } = renderHook(() => useDrawAssignmentsFilter(assignments))

    expect(result.current.pendingCount).toBe(2)
    expect(result.current.filteredAssignments).toHaveLength(3)

    act(() => result.current.setFilterPending('offen'))

    expect(result.current.filteredAssignments.map((a) => a.id)).toEqual([1, 3])
  })

  it('starts filtered when the view was requested before mounting', () => {
    requestPendingChangeRequestsView()

    const { result } = renderHook(() => useDrawAssignmentsFilter(assignments))

    expect(result.current.filterPending).toBe('offen')
  })

  it('switches to the filter when the view is requested while mounted', () => {
    const { result } = renderHook(() => useDrawAssignmentsFilter(assignments))
    expect(result.current.filterPending).toBe('alle')

    act(() => requestPendingChangeRequestsView())

    expect(result.current.filterPending).toBe('offen')
  })
})
