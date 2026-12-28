/**
 * Notification-preferences (HAP-43) API service module.
 *
 * Fetch wrapper for reading/toggling the authenticated account's per-type
 * push-notification preferences ("you won", "new door open") — mirrors
 * pushSubscriptionService's shape.
 */

import { authorizedFetch } from '../../utils/authorizedFetch'

const NOTIFICATION_PREFERENCES_URL = '/api/public/customer-portal/account/notification-preferences'

interface ApiErrorBody {
  error_code?: string
}

interface NotificationPreferencesResponse {
  notify_on_win: boolean
  notify_on_door_open: boolean
}

/** The account's push-notification preferences, one flag per notification type. */
export interface NotificationPreferences {
  win: boolean
  doorOpen: boolean
}

/** A partial update — omitted flags are left unchanged by the backend. */
export type NotificationPreferencesUpdate = Partial<NotificationPreferences>

/**
 * Thrown when a notification-preferences endpoint returns a non-2xx response.
 * Carries the backend's `error_code` so callers resolve a translated
 * message instead of rendering the raw `message` (per `.agents/AGENTS.md` §5).
 */
export class NotificationPreferencesApiError extends Error {
  readonly errorCode: string
  readonly status: number

  /**
   * @param message - English diagnostic message (never shown to end users).
   * @param errorCode - Stable, dot-namespaced backend error code.
   * @param status - HTTP status code of the failed response.
   */
  constructor(message: string, errorCode: string, status: number) {
    super(message)
    this.name = 'NotificationPreferencesApiError'
    this.errorCode = errorCode
    this.status = status
  }
}

/**
 * Parses a non-2xx response body and throws the corresponding error.
 * @param response - The failed fetch Response.
 * @returns Never returns — always throws.
 */
async function parseErrorAndThrow(response: Response): Promise<never> {
  const body = (await response.json().catch(() => ({}))) as ApiErrorBody
  throw new NotificationPreferencesApiError(
    `Request failed (HTTP ${response.status})`,
    body.error_code ?? 'unknown',
    response.status
  )
}

/**
 * Maps the backend's snake_case response to {@link NotificationPreferences}.
 * @param data - The parsed response body.
 * @returns The preferences in frontend shape.
 */
function toPreferences(data: NotificationPreferencesResponse): NotificationPreferences {
  return { win: data.notify_on_win, doorOpen: data.notify_on_door_open }
}

export const notificationPreferencesService = {
  /**
   * Read which notification types the authenticated account has enabled.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns The account's notification preferences.
   */
  getPreferences: async (accessToken: string): Promise<NotificationPreferences> => {
    const response = await authorizedFetch(NOTIFICATION_PREFERENCES_URL, accessToken)

    if (!response.ok) return parseErrorAndThrow(response)

    return toPreferences((await response.json()) as NotificationPreferencesResponse)
  },

  /**
   * Update one or both notification-type toggles.
   * @param update - The flags to change; omitted flags stay as they are.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns The persisted preferences after the update.
   */
  updatePreferences: async (
    update: NotificationPreferencesUpdate,
    accessToken: string
  ): Promise<NotificationPreferences> => {
    const body: Partial<NotificationPreferencesResponse> = {}
    if (update.win !== undefined) body.notify_on_win = update.win
    if (update.doorOpen !== undefined) body.notify_on_door_open = update.doorOpen

    const response = await authorizedFetch(NOTIFICATION_PREFERENCES_URL, accessToken, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })

    if (!response.ok) return parseErrorAndThrow(response)

    return toPreferences((await response.json()) as NotificationPreferencesResponse)
  },
}

export default notificationPreferencesService
