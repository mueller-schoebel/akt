import { analyticsService } from '@shared/services/analytics'
import type { EventName, EventProps } from '@shared/services/analytics'
import { ApiError } from '@shared/types'

/** Identical code + status within this window count once (a retry loop must not flood). */
export const API_ERROR_DEDUPE_WINDOW_MS = 5_000
/** Upper bound for remembered keys; older entries are pruned first. */
const MAX_REMEMBERED_KEYS = 100
/** Reported when the backend sent no usable (dot-namespaced) code. */
const UNKNOWN_ERROR_CODE = 'unknown.error'
/** Statuses reported as their own value; other 4xx collapse into `4xx`. */
const EXACT_STATUSES = ['400', '401', '403', '404', '409', '422', '429'] as const

type StatusClass = EventProps<'api_error'>['status_class']

/**
 * Collapses an HTTP status (as `ApiError.code`) into the closed `status_class` set.
 * @param code - `ApiError.code`: status as string, or `UNKNOWN` without a response.
 * @returns The status class; `network` when there is no usable 4xx/5xx status.
 */
export function toStatusClass(code: string): StatusClass {
  if ((EXACT_STATUSES as readonly string[]).includes(code)) return code as StatusClass
  const status = Number(code)
  if (status >= 500 && status < 600) return '5xx'
  if (status >= 400 && status < 500) return '4xx'
  return 'network'
}

/** Sends one catalog event; the `trackEvent` shape of the analytics service. */
type TrackFn = (name: Extract<EventName, 'api_error'>, props: EventProps<'api_error'>) => void

/**
 * Creates the `api_error` tracker used by `translateApiError` (AT-269).
 *
 * Sends only the backend `error_code` and the status class, never `message`, `details`, URLs or ids.
 * Counts every translated error, including expected control-flow codes such as
 * `draw.already_exists`: the UI branching on a code is still a failure the user saw. The same
 * `ApiError` instance is counted once, and an identical code + status is deduplicated within
 * `API_ERROR_DEDUPE_WINDOW_MS`. Never throws.
 * @param track - Delivery function (the analytics service, which is a no-op while the flag is off).
 * @param now - Clock in milliseconds, injectable for tests.
 * @returns A function that records one caught error.
 */
export function createApiErrorTracker(
  track: TrackFn,
  now: () => number = Date.now
): (error: unknown) => void {
  const seenErrors = new WeakSet<ApiError>()
  const lastSent = new Map<string, number>()

  return (error) => {
    try {
      if (!(error instanceof ApiError) || seenErrors.has(error)) return
      seenErrors.add(error)
      const status_class = toStatusClass(error.code)
      const error_code = (
        error.errorCode?.includes('.') ? error.errorCode : UNKNOWN_ERROR_CODE
      ) as EventProps<'api_error'>['error_code']
      const key = `${status_class}|${error_code}`
      const time = now()
      const previous = lastSent.get(key)
      if (previous !== undefined && time - previous < API_ERROR_DEDUPE_WINDOW_MS) return
      if (lastSent.size >= MAX_REMEMBERED_KEYS) lastSent.delete(lastSent.keys().next().value!)
      lastSent.set(key, time)
      track('api_error', { error_code, status_class })
    } catch {
      // Tracking must never affect error handling.
    }
  }
}

/** App-wide tracker; resolves `trackEvent` per call so the service can be swapped in tests. */
export const trackApiError = createApiErrorTracker((name, props) =>
  analyticsService.trackEvent(name, props)
)
