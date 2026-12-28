/**
 * useUsageStats Hook
 * Loads the Super-Admin usage stats once (AT-154, #1099), independently of the
 * other Super-Admin panels, so a failure here doesn't blank the rest.
 */

import { useEffect, useState } from 'react'
import { organizationService } from '@shared/services/organization/organizationService'
import type { UsageStats } from '@shared/types'

/** State returned by {@link useUsageStats}. */
interface UseUsageStatsResult {
  data: UsageStats | null
  loading: boolean
  /** The raw failure; the caller translates it with `translateApiError`. */
  error: unknown
}

/**
 * Fetches the platform-wide usage stats on mount.
 * @returns The stats plus loading and error state.
 */
export function useUsageStats(): UseUsageStatsResult {
  const [data, setData] = useState<UsageStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<unknown>(null)

  useEffect(function () {
    let cancelled = false
    organizationService
      .getUsageStats()
      .then(function (result) {
        if (!cancelled) setData(result)
      })
      .catch(function (err: unknown) {
        if (!cancelled) setError(err)
      })
      .finally(function () {
        if (!cancelled) setLoading(false)
      })
    return function () {
      cancelled = true
    }
  }, [])

  return { data, loading, error }
}
