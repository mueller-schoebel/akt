/**
 * Event catalog and property allowlist for usability tracking (AT-264).
 *
 * Single source of truth. The compile-time types and the runtime filter in `analyticsProperties.ts`
 * are both derived from the constants below, so they cannot drift apart.
 */

/** Count/rows/page buckets. Numbers are never sent raw. */
export const COUNT_BUCKETS = ['0', '1-3', '4-10', '11-50', '>50'] as const
/** Bucket label for a count, row number or page number. */
export type CountBucket = (typeof COUNT_BUCKETS)[number]

/** Entities that have a create/edit form (closed set, no free text). */
const FORM_NAMES = ['items', 'donators', 'customers', 'winning_numbers', 'blocks'] as const

/** Entity lists rendered by `EntityList`, keyed like its `entitiesKey` prop. */
const LIST_NAMES = [
  'items',
  'donators',
  'customers',
  'winning_numbers',
  'blocks',
  'assignments',
  'users',
  'organizations',
] as const

/** Sortable column keys across all lists; anything else is reported as `other`. */
const SORT_KEYS = [
  'name',
  'email',
  'role',
  'city',
  'notes',
  'number',
  'status',
  'created_at',
  'start_day',
  'quantity',
  'donator_name',
  'raffle_start_day',
  'unit_price',
  'blocks',
  'winning_numbers',
  'username',
  'is_active',
  'slug',
  'user_count',
  'item_count',
  'prize_units',
  'day',
  'item_name',
  'item_value',
  'winning_number',
  'customer_name',
  'customer_address',
  'delivery_method',
  'block_id',
  'other',
] as const

/** HTTP status classes of `api_error`: exact codes for the common ones, `4xx` for other 4xx, `network` without status. */
const STATUS_CLASSES = [
  '400',
  '401',
  '403',
  '404',
  '409',
  '422',
  '429',
  '4xx',
  '5xx',
  'network',
] as const

/** Closed value sets per property. `error_code` is pattern-checked instead (see analyticsProperties). */
export const PROPERTY_VALUES = {
  mode: ['create', 'edit'],
  is_rerun: [true, false],
  form: FORM_NAMES,
  list: LIST_NAMES,
  sort_key: SORT_KEYS,
  sort_order: ['asc', 'desc', 'none'],
  export_type: ['zip', 'individual', 'person'],
  fields_invalid_bucket: COUNT_BUCKETS,
  page_bucket: COUNT_BUCKETS,
  status_class: STATUS_CLASSES,
} as const

/** Every property name that may appear on any event. */
export type PropertyName = keyof typeof PROPERTY_VALUES | 'error_code'

/** Backend `error_code` shape, e.g. `draw.already_exists` (never a raw message). */
export type ErrorCode = `${string}.${string}`

/** Allowed value type of one property (closed set, or an `ErrorCode`). */
export type PropertyValue<K extends PropertyName> = K extends keyof typeof PROPERTY_VALUES
  ? (typeof PROPERTY_VALUES)[K][number]
  : ErrorCode

/** Event name -> allowed property names. */
export const EVENT_CATALOG = {
  draw_started: ['is_rerun'],
  draw_completed: ['is_rerun'],
  draw_failed: ['error_code'],
  form_opened: ['form', 'mode'],
  form_submitted: ['form', 'mode'],
  form_abandoned: ['form', 'mode'],
  form_validation_failed: ['form', 'fields_invalid_bucket'],
  export_menu_opened: [],
  export_used: ['export_type'],
  list_search_used: ['list'],
  list_sort_changed: ['list', 'sort_key', 'sort_order'],
  list_page_changed: ['list', 'page_bucket'],
  api_error: ['error_code', 'status_class'],
} as const satisfies Record<string, readonly PropertyName[]>

/** Names of all events that may be tracked. */
export type EventName = keyof typeof EVENT_CATALOG

/** Property object of one event, derived from `EVENT_CATALOG`. */
export type EventProps<N extends EventName> = {
  [K in (typeof EVENT_CATALOG)[N][number]]: PropertyValue<K>
}

/** Argument tuple of `trackEvent` after the name: required props, or none for prop-less events. */
export type EventArgs<N extends EventName> = (typeof EVENT_CATALOG)[N]['length'] extends 0
  ? []
  : [props: EventProps<N>]

/** Virtual pageview paths: one per navigation tab, never an id or query string. */
export const PAGE_PATHS = [
  '/home',
  '/customers',
  '/donators',
  '/items',
  '/draw',
  '/dashboard',
  '/demo-calendar-clock',
  '/users',
  '/settings',
  '/super-admin',
] as const
/** Allowed virtual pageview path. */
export type PagePath = (typeof PAGE_PATHS)[number]
