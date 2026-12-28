import { analyticsService, PROPERTY_VALUES, toCountBucket } from '@shared/services/analytics'
import type { EventProps } from '@shared/services/analytics'

type ListName = EventProps<'list_search_used'>['list']
type FormName = EventProps<'form_opened'>['form']
type SortKey = EventProps<'list_sort_changed'>['sort_key']

const LIST_NAMES: readonly string[] = PROPERTY_VALUES.list
/** Forms rendered by EntityList's own modal. `blocks` is excluded: BlockCreationModal reports itself. */
const FORM_NAMES: readonly string[] = ['items', 'donators', 'customers', 'winning_numbers']
const SORT_KEYS: readonly string[] = PROPERTY_VALUES.sort_key

/**
 * Maps an `entitiesKey` onto the tracking list name, or `null` for lists outside the catalog.
 * @param entitiesKey - The EntityList `entitiesKey` prop.
 * @returns The allowlisted list name, or `null` when the list must not be tracked.
 */
export const toListName = (entitiesKey: string): ListName | null =>
  LIST_NAMES.includes(entitiesKey) ? (entitiesKey as ListName) : null

/**
 * Reports a sort change; column keys outside the whitelist are reported as `other`.
 * @param entitiesKey - The EntityList `entitiesKey` prop.
 * @param sortBy - Column key now sorted by (undefined = sort cleared).
 * @param sortOrder - Direction now applied (undefined = sort cleared).
 */
export function trackListSort(entitiesKey: string, sortBy?: string, sortOrder?: 'asc' | 'desc') {
  const list = toListName(entitiesKey)
  if (!list) return
  const sort_key = (sortBy && SORT_KEYS.includes(sortBy) ? sortBy : 'other') as SortKey
  analyticsService.trackEvent('list_sort_changed', {
    list,
    sort_key,
    sort_order: sortOrder ?? 'none',
  })
}

/**
 * Reports a page change as a bucket (never the raw page number).
 * @param entitiesKey - The EntityList `entitiesKey` prop.
 * @param page - Page number navigated to.
 */
export function trackListPage(entitiesKey: string, page: number) {
  const list = toListName(entitiesKey)
  if (list)
    analyticsService.trackEvent('list_page_changed', { list, page_bucket: toCountBucket(page) })
}

/**
 * Reports that search was used (the search text itself is never passed on).
 * @param entitiesKey - The EntityList `entitiesKey` prop.
 */
export function trackListSearch(entitiesKey: string) {
  const list = toListName(entitiesKey)
  if (list) analyticsService.trackEvent('list_search_used', { list })
}

/**
 * Reports a create/edit form lifecycle step for entities that have a form.
 * @param entitiesKey - The EntityList `entitiesKey` prop.
 * @param event - Which lifecycle step happened.
 * @param mode - Whether a new entity is created or an existing one edited.
 */
export function trackListForm(
  entitiesKey: string,
  event: 'form_opened' | 'form_submitted' | 'form_abandoned',
  mode: 'create' | 'edit'
) {
  if (FORM_NAMES.includes(entitiesKey)) {
    analyticsService.trackEvent(event, { form: entitiesKey as FormName, mode })
  }
}
