import i18n from '@shared/i18n/i18n'
import { ApiError } from '@shared/types'
import { trackApiError } from './apiErrorTracking'

/**
 * Reads the donor names of `draw.donator_no_common_day` from the response's `fields`.
 * @param error - The caught API error.
 * @returns The names, or a translated placeholder if the backend sent none.
 */
function affectedDonators(error: ApiError): string {
  const names = (error.details?.fields as Record<string, unknown> | undefined)?.donators
  return typeof names === 'string' && names ? names : i18n.t('draw.results.donators_unknown')
}

/**
 * Reads the number the new value must reach from `year_metadata.highest_below_existing`.
 * @param error - The caught API error.
 * @returns The highest existing number, or an empty string for other errors.
 */
function highestExistingNumber(error: ApiError): string {
  const value = (error.details?.fields as Record<string, unknown> | undefined)
    ?.highest_existing_number
  return typeof value === 'string' ? value : ''
}

/**
 * Resolves a caught error to a translated, user-facing message.
 *
 * Backend domain errors carry a stable `error_code` (e.g. "user.username_exists") mapped to
 * `errors.<code>` in the locale files. If no specific translation exists for the code (older
 * backend, network error, unmapped case), falls back to a generic message selected by HTTP
 * status category, never the raw (often English-only) backend message text.
 *
 * Also records an `api_error` usability event (`error_code` + status class only, see
 * `apiErrorTracking`); that never alters the result and never throws.
 * @param error - The caught error, typically an ApiError from a failed API call.
 * @param fallbackMessage - Already-translated, screen-specific fallback (e.g. `t('items.form.save_error')`)
 *   used when the error isn't an ApiError or its status doesn't map to a specific category.
 * @returns A translated message safe to render in `message.error()` / `notification.error()`.
 */
export function translateApiError(error: unknown, fallbackMessage: string): string {
  if (!(error instanceof ApiError)) {
    return fallbackMessage
  }

  trackApiError(error)

  if (error.errorCode) {
    const key = `errors.${error.errorCode}`
    if (i18n.exists(key)) {
      return i18n.t(key, {
        donators: affectedDonators(error),
        highestExisting: highestExistingNumber(error),
      })
    }
  }

  const status = Number(error.code)
  switch (status) {
    case 401:
      return i18n.t('errors.unauthorized')
    case 403:
      return i18n.t('errors.forbidden')
    case 404:
      return i18n.t('errors.not_found')
    case 413:
      // Also covers a proxy-level 413 (Caddy request_body) that carries no error_code.
      return i18n.t('errors.request.too_large')
    case 400:
    case 409:
      return i18n.t('errors.invalid_input')
    default:
      return status >= 500 ? i18n.t('errors.server_error') : fallbackMessage
  }
}
