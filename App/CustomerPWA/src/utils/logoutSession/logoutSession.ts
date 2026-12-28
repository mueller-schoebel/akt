/**
 * The one logout path of the customer PWA (#996), used by `AppHeader` and
 * `KontoScreen` alike.
 *
 * With the refresh token in an HttpOnly cookie, clearing local state alone is
 * not a logout: a reload would silently restore the session. So every logout:
 * 1. drops this device's push subscription while the session still exists, so
 *    `authorizedFetch` can refresh an expired token (capped at 2 s; skipped
 *    when there is no token at all, then the subscription can only be removed
 *    by the browser or at the next login);
 * 2. ends the session locally (the generation bump also drops any refresh still
 *    in flight) and tells the other tabs;
 * 3. calls `/session/logout` inside the session lock (see {@link revokeServerSession}).
 * If the server cannot be reached, the user stays logged out locally and
 * `logoutFailed` shows a hint that a reload may restore the session; while it
 * is set, no restore runs and `sessionBootstrap` retries the logout when the
 * device comes back online.
 */

import { clearAuthSession, getAuthSession, setLogoutFailed } from '../authSession'
import { broadcastAuth } from '../authBroadcast'
import { withSessionLock } from '../sessionLock'
import { customerSessionService } from '../../services/customerSessionService'
import { pushSubscriptionService } from '../../services/pushSubscriptionService'

/** Upper bound for the push cleanup, so it never delays the server logout for long. */
const PUSH_CLEANUP_TIMEOUT_MS = 2000

/**
 * Revokes the cookie session (and the Bearer token, if given) server-side.
 * Runs inside the session lock and reads the CSRF cookie there, so it never
 * presents a cookie another tab is rotating. A 401 `auth.token_revoked` or
 * `auth.csrf_invalid` may mean the cookie was rotated just before: retried
 * once with the current cookie. A second such 401 means the cookie cannot
 * restore a session either (a restore would send the same cookie and header),
 * so it counts as done. If the lock is not granted in time, it runs without it.
 * @param accessToken - The access token to revoke too, if any.
 * @returns False if the server could not be reached or failed (the cookie may still be valid).
 */
export async function revokeServerSession(accessToken: string | null): Promise<boolean> {
  /**
   * The request plus the single retry.
   * @returns Whether the session is revoked (or cannot be restored).
   */
  const run = async (): Promise<boolean> => {
    let outcome = await customerSessionService.logout(accessToken)
    if (outcome === 'stale') outcome = await customerSessionService.logout(accessToken)
    return outcome !== 'failed'
  }
  try {
    return await withSessionLock(run)
  } catch {
    return run()
  }
}

/**
 * Logs the account out everywhere this tab can reach.
 * @returns True if the server confirmed (or there was nothing to revoke).
 */
export async function logoutSession(): Promise<boolean> {
  const { accessToken } = getAuthSession()
  if (accessToken) {
    let timer: ReturnType<typeof setTimeout> | undefined
    await Promise.race([
      pushSubscriptionService.removeThisDevice(accessToken),
      new Promise((resolve) => (timer = setTimeout(resolve, PUSH_CLEANUP_TIMEOUT_MS))),
    ])
    clearTimeout(timer)
  }
  // The push cleanup may have refreshed the token; revoke the current one.
  const tokenToRevoke = getAuthSession().accessToken ?? accessToken
  clearAuthSession()
  broadcastAuth('logout')
  const ok = await revokeServerSession(tokenToRevoke)
  if (!ok) setLogoutFailed(true)
  return ok
}
