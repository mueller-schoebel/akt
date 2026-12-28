/**
 * Year metadata completeness hook module.
 *
 * Provides whether a given tombola year already has its required metadata
 * entered, so the draw section can gate "Auslosung starten" on it (AT-136).
 */

import { useEffect, useState } from 'react'
import { yearMetadataService } from '@shared/services/yearMetadata'
import { eventBus, EVENTS } from '@shared/utils'

interface UseYearMetadataStatusResult {
  metadataExists: boolean
  isLoading: boolean
}

/**
 * Hook for checking whether year metadata has been entered for a year.
 *
 * Backs the AT-136 client-side gate: `yearMetadataService.getMetadata(year)`
 * resolves to `null` until an admin has saved the required fields (see
 * `YearMetadataManager`) — this mirrors the backend's own gate
 * (`draw.year_metadata_missing`), which is the actual enforcement point.
 * Fails closed (`metadataExists: false`) on request errors, unlike
 * `useYearHasDraw`'s fail-open: a transient failure here should not let a
 * user attempt a draw the backend is about to reject anyway.
 * Re-checks on `EVENTS.YEAR_METADATA_UPDATED` in addition to on mount/year
 * change, so saving metadata in the same combined tab immediately enables
 * the draw button without a reload.
 * @param year - The tombola year to check.
 * @returns Whether metadata exists for the year, and whether that check is still loading.
 */
export const useYearMetadataStatus = (year: number): UseYearMetadataStatusResult => {
  const [metadataExists, setMetadataExists] = useState(false)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let cancelled = false

    /** Fetches and applies the current metadata-completeness status for `year`. */
    const checkMetadata = () => {
      setIsLoading(true)
      yearMetadataService
        .getMetadata(year)
        .then((metadata) => {
          if (!cancelled) setMetadataExists(metadata !== null)
        })
        .catch((error: unknown) => {
          console.error('Failed to check year metadata status for year', year, error)
          if (!cancelled) setMetadataExists(false)
        })
        .finally(() => {
          if (!cancelled) setIsLoading(false)
        })
    }

    checkMetadata()
    const unsubscribe = eventBus.on(EVENTS.YEAR_METADATA_UPDATED, checkMetadata)

    return () => {
      cancelled = true
      unsubscribe()
    }
  }, [year])

  return { metadataExists, isLoading }
}
