/**
 * Refresh-race state for `sessionRefresh` (#862, #996): the errors for a refresh
 * that has not settled or whose session is lost, the memory of a rejected
 * refresh cookie, and the wait for another tab's rotated cookie.
 *
 * Port of the admin app's `App/Frontend/src/shared/services/api/apiService/refreshRace.ts`;
 * keep both in step when the backend's reuse semantics change.
 */

import { endSessionForToken } from '../authSession'
import { clearCustomerCsrfToken, getCustomerCsrfToken } from '../csrfCookie'

/**
 * A refresh got 401 `auth.token_revoked`, but the server kept the cookies and
 * the CSRF cookie did not change within the wait. Transient: the session is not
 * ended and the rejected cookie is not replayed.
 */
export class RefreshNotSettledError extends Error {
  /** Creates the error with a fixed, log-only message. */
  constructor() {
    super('Refresh token was rotated elsewhere; the rotated cookie has not arrived yet')
    this.name = 'RefreshNotSettledError'
  }
}

/** The rejected cookie stayed unchanged past the reuse grace window: the session is lost here. */
export class RefreshSessionLostError extends Error {
  /** Creates the error with a fixed, log-only message. */
  constructor() {
    super('Refresh cookie was rotated elsewhere and never arrived; session lost in this browser')
    this.name = 'RefreshSessionLostError'
  }
}

/** Backend reuse grace window (`AUTH_REFRESH_REUSE_GRACE`, 10 s) plus a 5 s buffer. */
const REJECTED_COOKIE_DEAD_AFTER_MS = 15_000
/** How long to wait for a rotation still in flight in another tab. */
const ROTATED_COOKIE_WAIT_MS = 1000
/** Poll interval while waiting for the rotated CSRF cookie. */
const ROTATED_COOKIE_POLL_MS = 50

/** The CSRF cookie of the last refresh that ended "not settled", and when; never sent again. */
let rejected: { csrf: string; at: number } | null = null

/**
 * Waits until the CSRF cookie no longer equals `sentCsrf` or the wait runs out.
 * @param sentCsrf - The CSRF token the failed attempt sent.
 * @returns The CSRF cookie after the wait (null if deleted).
 */
export async function waitForCookieChange(sentCsrf: string | null): Promise<string | null> {
  const deadline = Date.now() + ROTATED_COOKIE_WAIT_MS
  while (Date.now() < deadline && getCustomerCsrfToken() === sentCsrf) {
    await new Promise((resolve) => setTimeout(resolve, ROTATED_COOKIE_POLL_MS))
  }
  return getCustomerCsrfToken()
}

/**
 * Remembers `csrf` as rejected (now), or forgets the rejection after a success.
 * @param csrf - The rejected CSRF cookie, or null to forget.
 */
export function setRejectedCookie(csrf: string | null): void {
  rejected = csrf === null ? null : { csrf, at: Date.now() }
}

/**
 * Throws if `sentCsrf` is the cookie a previous refresh was rejected with.
 * Within the grace window the failure is transient; after it the session is
 * lost here, so it ends locally and the CSRF cookie is dropped, so neither a
 * logout nor a reload's restore sends the rejected cookie again.
 * @param sentCsrf - The CSRF cookie about to be sent.
 * @throws {RefreshNotSettledError | RefreshSessionLostError} When it was rejected before.
 */
export function assertCookieNotRejected(sentCsrf: string | null): void {
  if (!rejected || sentCsrf !== rejected.csrf) return
  if (Date.now() - rejected.at <= REJECTED_COOKIE_DEAD_AFTER_MS) throw new RefreshNotSettledError()
  rejected = null
  clearCustomerCsrfToken()
  endSessionForToken(null)
  throw new RefreshSessionLostError()
}

/** Test-only: forget any rejected cookie. */
export function resetRefreshRaceForTests(): void {
  rejected = null
}
