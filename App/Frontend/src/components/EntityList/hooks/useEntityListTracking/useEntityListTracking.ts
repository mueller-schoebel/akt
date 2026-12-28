import { useRef } from 'react'
import type { SortOrder } from '../../EntityList.types'
import { trackListPage, trackListSearch, trackListSort } from '../../utils/entityListTracking'

/**
 * Adds usability tracking (AT-268) to EntityList's search, sort and pagination handlers.
 *
 * Centralized here so no screen has to instrument its list. Search is reported once per
 * search session (empty to non-empty), never with the search text. The tracking layer is a
 * no-op unless analytics is enabled, so this adds no network traffic by default.
 * @param entitiesKey - The EntityList `entitiesKey` prop (selects the allowlisted list name).
 * @param setPage - Page setter to wrap.
 * @param setSort - Sort setter to wrap.
 * @returns A search reporter and tracking versions of the page and sort setters.
 */
export function useEntityListTracking(
  entitiesKey: string,
  setPage: (page: number) => void,
  setSort: (sortBy?: string, sortOrder?: SortOrder) => void
) {
  const searchActive = useRef(false)
  return {
    trackSearch(text: string) {
      const active = text.trim() !== ''
      if (active && !searchActive.current) trackListSearch(entitiesKey)
      searchActive.current = active
    },
    setPage(page: number) {
      trackListPage(entitiesKey, page)
      setPage(page)
    },
    setSort(sortBy?: string, sortOrder?: SortOrder) {
      trackListSort(entitiesKey, sortBy, sortOrder)
      setSort(sortBy, sortOrder)
    },
  }
}
