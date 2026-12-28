import { useEffect } from 'react'
import { analyticsService } from '@shared/services/analytics'
import type { PagePath } from '@shared/services/analytics'

/**
 * Reports a virtual pageview whenever the active navigation tab changes (AT-267).
 *
 * The app has no URL router, so the tab key is the route: `draw` becomes `/draw`. Only the
 * fixed tab patterns are ever reported (the service rejects anything else), never ids or
 * query strings. Demo organizations are excluded from tracking (concept decision E9).
 * @param tab - Key of the active navigation tab (or `super-admin`).
 * @param suppressed - Whether tracking must be switched off for this session (demo org).
 */
export function usePageViewTracking(tab: string, suppressed: boolean): void {
  useEffect(() => {
    analyticsService.setSuppressed(suppressed)
  }, [suppressed])

  useEffect(() => {
    // Cast is safe: trackPageView re-validates against the PAGE_PATHS allowlist at runtime.
    analyticsService.trackPageView(`/${tab}` as PagePath)
  }, [tab])
}
