/**
 * Year draw-status hook module.
 *
 * Provides whether a given tombola year already has a draw, so prize/block
 * management screens can lock themselves (AT-146).
 */

import { useEffect, useState } from 'react'
import { drawService } from '@shared/services/draw'
import { eventBus, EVENTS } from '@shared/utils'

interface UseYearHasDrawResult {
  hasDraw: boolean
  isLoading: boolean
}

/**
 * Hook for checking whether a draw has already been run for a year.
 *
 * Backs the AT-146 lock: once `DrawService.getLatestDraw(year)` resolves to
 * a non-null result, prize/block create/edit/delete actions for that year
 * should be disabled — the backend enforces the same rule, this only drives
 * the UI's proactive lock state. Fails open (`hasDraw: false`) on request
 * errors, since a transient status-check failure shouldn't block otherwise
 * legitimate management actions; the backend remains the actual gate.
 * Re-checks on `EVENTS.DRAW_UPDATED` in addition to on mount/year change —
 * without it, executing a draw while a prize/block screen is already
 * mounted (AntD `Tabs` keeps inactive panes alive) left the create button
 * visible until the year was changed or the page reloaded.
 * @param year - The tombola year to check.
 * @returns Whether the year already has a draw, and whether that check is still loading.
 * @example
 * ```typescript
 * function ItemList() {
 *   const { currentYear } = useYear();
 *   const { hasDraw } = useYearHasDraw(currentYear);
 *
 *   return <EntityList hideCreateButton={hasDraw} ... />;
 * }
 * ```
 */
export const useYearHasDraw = (year: number): UseYearHasDrawResult => {
  const [hasDraw, setHasDraw] = useState(false)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let cancelled = false

    /** Fetches and applies the current draw status for `year`. */
    const checkDraw = () => {
      setIsLoading(true)
      drawService
        .getLatestDraw(year)
        .then((draw) => {
          if (!cancelled) setHasDraw(draw !== null)
        })
        .catch((error: unknown) => {
          console.error('Failed to check draw status for year', year, error)
          if (!cancelled) setHasDraw(false)
        })
        .finally(() => {
          if (!cancelled) setIsLoading(false)
        })
    }

    checkDraw()
    const unsubscribe = eventBus.on(EVENTS.DRAW_UPDATED, checkDraw)

    return () => {
      cancelled = true
      unsubscribe()
    }
  }, [year])

  return { hasDraw, isLoading }
}
