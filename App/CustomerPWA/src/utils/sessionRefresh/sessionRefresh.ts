/**
 * Silent refresh of the customer session via the HttpOnly cookie (#996).
 *
 * Port of the admin app's `tokenRefresh.ts` onto `fetch`:
 * - single flight: concurrent callers (N parallel 401s, StrictMode) share one request;
 * - the cross-tab session lock (`sessionLock`), because every refresh rotates the shared cookie
 *   (logout takes the same lock);
 * - a cookie the server rejected is never sent again (#862, see `refreshRace`).
 *
 * Each tab still rotates the cookie once for its own access token: tokens live only in each
 * tab's memory, so a tab that finds the cookie already rotated by another tab cannot skip its
 * own refresh (it would have no token).
 */

import { getSessionGeneration, setAuthSession } from '../authSession'
import { getCustomerCsrfToken } from '../csrfCookie'
import { withSessionLock } from '../sessionLock'
import { CustomerSessionError, customerSessionService } from '../../services/customerSessionService'
import {
  assertCookieNotRejected,
  RefreshNotSettledError,
  RefreshSessionLostError,
  setRejectedCookie,
  waitForCookieChange,
} from './refreshRace'

/** There is no CSRF cookie, so there is no cookie session to refresh. */
export class NoSessionError extends Error {
  /** Creates the error with a fixed, log-only message. */
  constructor() {
    super('No customer session cookie')
    this.name = 'NoSessionError'
  }
}

/** The session was ended locally (logout) while the refresh ran; its result was dropped. */
export class SessionSupersededError extends Error {
  /** Creates the error with a fixed, log-only message. */
  constructor() {
    super('Session ended locally during the refresh')
    this.name = 'SessionSupersededError'
  }
}

let refreshInFlight: Promise<string> | null = null

/**
 * One refresh attempt plus the decision after a 401 `auth.token_revoked`/`auth.csrf_invalid`
 * (another tab may have rotated the cookie: retry with the new one, wait briefly, or remember
 * the cookie as rejected). Mirrors the admin app's `attemptRefresh`.
 * @param retriesLeft - How many more requests a rotated cookie may trigger.
 * @returns The new access token.
 * @throws {unknown} The failure, or a {@link RefreshNotSettledError}.
 */
async function attemptRefresh(retriesLeft: number): Promise<string> {
  const sentCsrf = getCustomerCsrfToken()
  assertCookieNotRejected(sentCsrf)
  if (sentCsrf === null) throw new NoSessionError()
  const generation = getSessionGeneration()
  try {
    const result = await customerSessionService.refresh(sentCsrf)
    setRejectedCookie(null)
    if (getSessionGeneration() !== generation) throw new SessionSupersededError()
    setAuthSession(result.accessToken, result.account.email)
    return result.accessToken
  } catch (error) {
    if (!(error instanceof CustomerSessionError) || error.status !== 401) throw error
    const { errorCode } = error
    if (errorCode !== 'auth.token_revoked' && errorCode !== 'auth.csrf_invalid') throw error
    let currentCsrf = getCustomerCsrfToken()
    if (currentCsrf === null) throw error
    if (currentCsrf === sentCsrf) {
      // csrf_invalid with an unchanged cookie cannot resolve itself.
      if (errorCode !== 'auth.token_revoked') throw error
      if (retriesLeft > 0) currentCsrf = await waitForCookieChange(sentCsrf)
      if (currentCsrf === null) throw error
    }
    if (currentCsrf !== sentCsrf && retriesLeft > 0) return attemptRefresh(retriesLeft - 1)
    if (currentCsrf === sentCsrf) setRejectedCookie(sentCsrf)
    throw new RefreshNotSettledError()
  }
}

/**
 * Exchanges the refresh cookie for a new access token, stores it in memory
 * (unless the session was ended meanwhile) and returns it. Concurrent callers
 * share one request.
 * @returns The new access token.
 * @throws {unknown} See {@link isSessionDead} for how to read the failure.
 */
export function refreshSession(): Promise<string> {
  if (!refreshInFlight) {
    refreshInFlight = withSessionLock(() => attemptRefresh(1)).finally(() => {
      refreshInFlight = null
    })
  }
  return refreshInFlight
}

/**
 * Whether a failed refresh means the session is over (end it locally, no logout
 * request, #1039) rather than a transient problem (offline, timeout, lock wait timeout,
 * 429, 5xx, not settled),
 * in which case the session is kept.
 * @param error - The error `refreshSession` failed with.
 * @returns True if the session is dead.
 */
export function isSessionDead(error: unknown): boolean {
  if (error instanceof NoSessionError || error instanceof RefreshSessionLostError) return true
  if (error instanceof CustomerSessionError) {
    return error.status === 401 || error.status === 403 || error.status === 422
  }
  return false
}

/** Test-only: drop the in-flight refresh. */
export function resetSessionRefreshForTests(): void {
  refreshInFlight = null
}
