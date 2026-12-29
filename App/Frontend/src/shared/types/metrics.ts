/**
 * Platform metrics types (Super Admin only). Aggregates only; a `null` count
 * was withheld by the backend because it is too small to be shown.
 */

/** Login count of an organization as a class; this response never holds the exact number. */
export type LoginClass = '0' | '1-5' | '6-20' | '>20'

/** One event type's counts, aligned with {@link OrganizationMetricsResponse.weeks}. */
export interface MetricSeries {
  /** Sum of all weeks, or `null` if a week is withheld. */
  total: number | null
  weeks: (number | null)[]
}

/** The figures of one organization. */
export interface OrganizationMetrics {
  id: string
  name: string
  /** Monday (`YYYY-MM-DD`, UTC) of the newest action, logins excluded. */
  last_action_week: string | null
  login_class: LoginClass
  /** Series per event type, e.g. `item.created`. */
  metrics: Record<string, MetricSeries>
}

/** Response of `GET /api/admin/metrics/organizations`. */
export interface OrganizationMetricsResponse {
  /** Mondays (`YYYY-MM-DD`, UTC), oldest first; the last week is incomplete. */
  weeks: string[]
  /** Customer counts from 1 up to one below this are withheld. */
  min_group_size: number
  /** Number of days `login_class` covers. */
  login_window_days: number
  organizations: OrganizationMetrics[]
}
