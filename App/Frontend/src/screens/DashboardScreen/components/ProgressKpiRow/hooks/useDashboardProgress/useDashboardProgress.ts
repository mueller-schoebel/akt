/**
 * useDashboardProgress Hook
 * Loads the dashboard's KPI row for one year (#1097), independently of the
 * breakdown charts, so a failure here doesn't blank the rest of the dashboard.
 */

import { useEffect, useState } from 'react'
import { dashboardService } from '@shared/services/dashboard'
import type { DashboardProgress } from '@shared/types'

/** State returned by {@link useDashboardProgress}. */
interface UseDashboardProgressResult {
  progress: DashboardProgress | null
  loading: boolean
  /** The raw failure; the caller translates it with `translateApiError`. */
  error: unknown
}

/**
 * Fetches the year-progress KPIs whenever the year changes.
 * @param year - The tombola year.
 * @returns The KPIs plus loading and error state.
 */
export function useDashboardProgress(year: number): UseDashboardProgressResult {
  const [progress, setProgress] = useState<DashboardProgress | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<unknown>(null)

  useEffect(
    function () {
      let cancelled = false
      setLoading(true)
      setError(null)
      dashboardService
        .getProgress(year)
        .then(function (data) {
          if (!cancelled) setProgress(data)
        })
        .catch(function (err: unknown) {
          if (cancelled) return
          setProgress(null)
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

  return { progress, loading, error }
}
