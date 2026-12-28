/**
 * useLatestDraw Hook
 * Loads the latest draw result for a year and keeps it in sync with
 * winning-number changes elsewhere in the app — extracted from
 * DrawResults.tsx (which had no line budget left) while fixing an
 * unstable-dependency refetch-loop bug found in review (same class as
 * AT-199): loadLatestDraw closed over message/t directly, so a fresh
 * reference on either retriggered the mount effect and the eventBus
 * subscriptions below, which are keyed on loadLatestDraw's identity.
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { App } from 'antd'
import { useTranslation } from 'react-i18next'
import { drawService } from '@shared/services/draw'
import { isApiError, eventBus, EVENTS } from '@shared/utils'
import type { DrawResult } from '@shared/types/draw'

/**
 * Loads the latest draw result for `year` on mount and whenever a winning
 * number is added/removed elsewhere or open change requests are requested
 * (HAP-44), via the shared eventBus.
 * @param year - The tombola year to load the latest draw for.
 * @returns The latest draw (or null), its setter for optimistic updates
 *   elsewhere in DrawResults, and whether the initial/a triggered load is in flight.
 */
export function useLatestDraw(year: number) {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const [latestDraw, setLatestDraw] = useState<DrawResult | null>(null)
  const [loading, setLoading] = useState(false)

  const messageRef = useRef(message)
  messageRef.current = message
  const tRef = useRef(t)
  tRef.current = t

  const loadLatestDraw = useCallback(async () => {
    setLoading(true)
    try {
      setLatestDraw(await drawService.getLatestDraw(year))
    } catch (error: unknown) {
      if (isApiError(error) && error.code !== '404') {
        messageRef.current.error(tRef.current('draw.results.load_error'))
      }
    } finally {
      setLoading(false)
    }
  }, [year])

  useEffect(() => {
    loadLatestDraw()
  }, [loadLatestDraw])

  useEffect(() => {
    const unsubAdded = eventBus.on(EVENTS.WINNING_NUMBER_ADDED, loadLatestDraw)
    const unsubRemoved = eventBus.on(EVENTS.WINNING_NUMBER_REMOVED, loadLatestDraw)
    // Customers submit change requests from the PWA at any time, so a
    // request to view them (HAP-44) must not show a stale list.
    const unsubPending = eventBus.on(EVENTS.SHOW_PENDING_CHANGE_REQUESTS, loadLatestDraw)
    return () => {
      unsubAdded()
      unsubRemoved()
      unsubPending()
    }
  }, [loadLatestDraw])

  return { latestDraw, setLatestDraw, loading }
}
