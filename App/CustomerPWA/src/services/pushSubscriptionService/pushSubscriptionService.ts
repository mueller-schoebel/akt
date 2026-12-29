/**
 * Push subscription (HAP-27) API service module.
 *
 * Fetch wrapper for reading the server's VAPID public key and
 * capturing/removing the authenticated account's browser push
 * subscription — mirrors customerAccountService's shape.
 */

import { authorizedFetch } from '../../utils/authorizedFetch'

interface ApiErrorBody {
  error_code?: string
}

/**
 * Thrown when a push-subscription endpoint returns a non-2xx response.
 * Carries the backend's `error_code` so callers resolve a translated
 * message instead of rendering the raw `message` (per `.agents/AGENTS.md` §5).
 */
export class PushSubscriptionApiError extends Error {
  readonly errorCode: string
  readonly status: number

  /**
   * @param message - English diagnostic message (never shown to end users).
   * @param errorCode - Stable, dot-namespaced backend error code.
   * @param status - HTTP status code of the failed response.
   */
  constructor(message: string, errorCode: string, status: number) {
    super(message)
    this.name = 'PushSubscriptionApiError'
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
  throw new PushSubscriptionApiError(
    `Request failed (HTTP ${response.status})`,
    body.error_code ?? 'unknown',
    response.status
  )
}

export const pushSubscriptionService = {
  /**
   * Fetch the server's VAPID public key for PushManager.subscribe().
   * @returns The base64url-encoded public key.
   */
  getVapidPublicKey: async (): Promise<string> => {
    const response = await fetch('/api/public/customer-portal/vapid-public-key')

    if (!response.ok) return parseErrorAndThrow(response)

    const data = (await response.json()) as { public_key: string }
    return data.public_key
  },

  /**
   * Capture (or refresh) the authenticated account's browser push subscription.
   * @param endpoint - The push service URL from `PushSubscription.toJSON()`.
   * @param p256dh - Base64url-encoded client public key.
   * @param auth - Base64url-encoded client auth secret.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns Nothing; throws on failure.
   */
  subscribe: async (
    endpoint: string,
    p256dh: string,
    auth: string,
    accessToken: string
  ): Promise<void> => {
    const response = await authorizedFetch(
      '/api/public/customer-portal/account/push/subscribe',
      accessToken,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ endpoint, keys: { p256dh, auth } }),
      }
    )

    if (!response.ok) return parseErrorAndThrow(response)
  },

  /**
   * Remove the authenticated account's browser push subscription.
   * @param endpoint - The push service URL to remove.
   * @param accessToken - The authenticated account's JWT access token.
   * @returns Nothing; throws on failure other than "already removed".
   */
  unsubscribe: async (endpoint: string, accessToken: string): Promise<void> => {
    const response = await authorizedFetch(
      '/api/public/customer-portal/account/push/unsubscribe',
      accessToken,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ endpoint }),
      }
    )

    if (!response.ok && response.status !== 404) return parseErrorAndThrow(response)
  },

  /**
   * Best-effort removal of this browser's push subscription on logout (#993):
   * the backend row first (needs the still-valid token), then the browser's
   * own subscription, so the next account on a shared device gets a fresh
   * endpoint instead of the previous owner's. Uses `getRegistration()`, not
   * `serviceWorker.ready`, which never settles without a registered worker.
   * @param accessToken - The logging-out account's JWT access token.
   * @returns Resolves once done; never rejects.
   */
  removeThisDevice: async (accessToken: string): Promise<void> => {
    try {
      const registration = await navigator.serviceWorker?.getRegistration()
      const subscription = await registration?.pushManager.getSubscription()
      if (!subscription) return
      await pushSubscriptionService.unsubscribe(subscription.endpoint, accessToken).catch(() => {})
      await subscription.unsubscribe()
    } catch {
      // Best-effort — logout must never be blocked by push cleanup.
    }
  },

  /**
   * Best-effort removal of only the browser's own subscription, for an account
   * that was just deleted: its backend rows went with it and its token is dead (#84).
   * @returns Resolves once done; never rejects.
   */
  removeFromBrowser: async (): Promise<void> => {
    try {
      const registration = await navigator.serviceWorker?.getRegistration()
      const subscription = await registration?.pushManager.getSubscription()
      await subscription?.unsubscribe()
    } catch {
      // Best-effort — the account is already gone.
    }
  },
}

export default pushSubscriptionService
