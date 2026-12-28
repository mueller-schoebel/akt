/**
 * useDeliveryByDay Hook
 * Loads the dashboard's delivery chart for one year (#1098), independently of
 * the other dashboard cards, so a failure here doesn't blank the rest.
 */

import { useEffect, useState } from 'react'
import { dashboardService } from '@shared/services/dashboard'
import type { DashboardDeliveryByDay } from '@shared/types'

/** State returned by {@link useDeliveryByDay}. */
interface UseDeliveryByDayResult {
  data: DashboardDeliveryByDay | null
  loading: boolean
  /** The raw failure; the caller translates it with `translateApiError`. */
  error: unknown
}

/**
 * Fetches units per door day and status whenever the year changes.
 * @param year - The tombola year.
 * @returns The chart data plus loading and error state.
 */
export function useDeliveryByDay(year: number): UseDeliveryByDayResult {
  const [data, setData] = useState<DashboardDeliveryByDay | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<unknown>(null)

  useEffect(
    function () {
      let cancelled = false
      setLoading(true)
      setError(null)
      dashboardService
        .getDeliveryByDay(year)
        .then(function (result) {
          if (!cancelled) setData(result)
        })
        .catch(function (err: unknown) {
          if (cancelled) return
          setData(null)
          setError(err)
        })
        .finally(function () {
          if (!cancelled) setLoading(false)
        })
      return function () {
        cancelled = true
      }
    },
    [year]
  )

  return { data, loading, error }
}
