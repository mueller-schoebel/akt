import { analyticsService } from '@shared/services/analytics'
import { isApiError } from '@shared/utils'

/**
 * Reports the start, completion or failure of a draw execution (AT-268), then passes the
 * result through unchanged.
 *
 * `is_rerun` is the force flag: a forced run only happens after the user confirmed the
 * "overwrite existing draw" dialog, so `draw_started` with `is_rerun: true` is the
 * "force re-run confirmed" signal. Failures report the backend `error_code` only (never the
 * message); a failure without a code is reported as `unknown.error`.
 * @param isRerun - Whether the draw is executed with `force` (re-run over an existing draw).
 * @param execution - The in-flight draw request.
 * @returns The same promise outcome, so callers keep their own success/error handling.
 */
export async function trackDrawExecution<T>(isRerun: boolean, execution: Promise<T>): Promise<T> {
  analyticsService.trackEvent('draw_started', { is_rerun: isRerun })
  try {
    const result = await execution
    analyticsService.trackEvent('draw_completed', { is_rerun: isRerun })
    return result
  } catch (error: unknown) {
    const code = isApiError(error) ? error.errorCode : undefined
    analyticsService.trackEvent('draw_failed', {
      error_code: code?.includes('.') ? (code as `${string}.${string}`) : 'unknown.error',
    })
    throw error
  }
}
