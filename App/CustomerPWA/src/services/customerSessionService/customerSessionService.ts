/**
 * Cookie session endpoints of the customer portal (#996): refresh and logout.
 *
 * The refresh token is an HttpOnly cookie (`customer_refresh_token`, only sent
 * to `/account/session/*`); both calls prove the cookie with the JS-readable
 * CSRF cookie in `X-CSRF-TOKEN`. PWA and API are same-origin (Caddy in
 * production, Vite proxy in dev), so `credentials: 'same-origin'` sends the
 * cookie. Backend contract: `Docs/documentation/specs/customer/customer-session.md`.
 */

import { getCustomerCsrfToken } from '../../utils/csrfCookie'

const ACCOUNT_BASE = '/api/public/customer-portal/account'
const SESSION_BASE = `${ACCOUNT_BASE}/session`
/** Abort a session request after this long, so a hung connection never blocks the lock or the UI. */
const REQUEST_TIMEOUT_MS = 10_000

/**
 * Result of one logout request:
 * - `done`: revoked, or there is no session the cookie could restore (2xx, or a 401 whose code
 *   says the cookie is missing/expired/invalid);
 * - `stale`: 401 `auth.token_revoked`/`auth.csrf_invalid`, the cookie may have been rotated
 *   meanwhile, so the caller retries once with the current cookie;
 * - `failed`: not reached or server error (network, timeout, 429, 5xx); the cookie may still be valid.
 */
export type LogoutOutcome = 'done' | 'stale' | 'failed'

const STALE_COOKIE_CODES = new Set(['auth.token_revoked', 'auth.csrf_invalid'])

/**
 * Reads the `error_code` of a failed response.
 * @param response - The non-2xx response.
 * @returns The code, or `unknown`.
 */
async function errorCodeOf(response: Response): Promise<string> {
  const body = (await response.json().catch(() => ({}))) as { error_code?: string }
  return body.error_code ?? 'unknown'
}

/** Account fields the session endpoints return. */
export interface SessionAccount {
  email: string
}

/** Result of a successful refresh. */
export interface RefreshResult {
  accessToken: string
  account: SessionAccount
}

/**
 * Thrown when a session endpoint answers non-2xx. Carries the backend's
 * `error_code` so callers can translate or branch on it, never on the message.
 */
export class CustomerSessionError extends Error {
  readonly errorCode: string
  readonly status: number

  /**
   * @param errorCode - Stable, dot-namespaced backend error code.
   * @param status - HTTP status code of the failed response.
   */
  constructor(errorCode: string, status: number) {
    super(`Session request failed (HTTP ${status})`)
    this.name = 'CustomerSessionError'
    this.errorCode = errorCode
    this.status = status
  }
}

export const customerSessionService = {
  /**
   * Rotates the refresh cookie and returns a new access token.
   * @param csrfToken - Value of the CSRF cookie to send as `X-CSRF-TOKEN`.
   * @returns The new access token and the account.
   * @throws {CustomerSessionError} On a non-2xx answer; a network failure or timeout rejects with the fetch error.
   */
  refresh: async (csrfToken: string): Promise<RefreshResult> => {
    const response = await fetch(`${SESSION_BASE}/refresh`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'X-CSRF-TOKEN': csrfToken },
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    })
    if (!response.ok) throw new CustomerSessionError(await errorCodeOf(response), response.status)
    const data = (await response.json()) as { access_token: string; account: SessionAccount }
    return { accessToken: data.access_token, account: { email: data.account.email } }
  },

  /**
   * One `/session/logout` request: revokes the Bearer token and/or the cookie's
   * token with their family and deletes the cookies. Reads the CSRF cookie at
   * call time, so call it inside the session lock. Never rejects.
   * @param accessToken - The access token to revoke too, if any.
   * @returns See {@link LogoutOutcome}; `done` when there was nothing to send.
   */
  logout: async (accessToken: string | null): Promise<LogoutOutcome> => {
    const csrfToken = getCustomerCsrfToken()
    if (!accessToken && !csrfToken) return 'done'
    const headers: Record<string, string> = {}
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`
    if (csrfToken) headers['X-CSRF-TOKEN'] = csrfToken
    try {
      const response = await fetch(`${SESSION_BASE}/logout`, {
        method: 'POST',
        credentials: 'same-origin',
        // Still sent if the user closes the PWA right after tapping "Abmelden".
        keepalive: true,
        headers,
        signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
      })
      if (response.ok) return 'done'
      if (response.status !== 401) return 'failed'
      return STALE_COOKIE_CODES.has(await errorCodeOf(response)) ? 'stale' : 'done'
    } catch {
      return 'failed'
    }
  },

  /**
   * Logout of a pre-#996 session through the legacy `POST /account/logout`
   * (kept until PR 4): the only endpoint that revokes a body `refresh_token`
   * (if it belongs to the Bearer's account). It also revokes the access token's
   * family and deletes the cookies. Never rejects.
   * @param accessToken - The legacy access token (the endpoint requires it).
   * @param refreshToken - The legacy refresh token, if one was stored.
   * @returns False only on a network failure/timeout (worth one retry); true otherwise,
   *   including a 401 for an expired legacy access token, where nothing more can be done.
   */
  legacyLogout: async (accessToken: string, refreshToken: string | null): Promise<boolean> => {
    try {
      await fetch(`${ACCOUNT_BASE}/logout`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          ...(refreshToken ? { 'Content-Type': 'application/json' } : {}),
        },
        ...(refreshToken ? { body: JSON.stringify({ refresh_token: refreshToken }) } : {}),
        signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
      })
      return true
    } catch {
      return false
    }
  },
}

export default customerSessionService
