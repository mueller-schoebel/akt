/**
 * Refresh-race state for `tokenRefresh` (#862): the errors for a refresh that has not settled or
 * whose session is lost, the memory of a rejected refresh cookie, and the wait for another tab's
 * rotated cookie. Split out of tokenRefresh.ts (200-line convention).
 */
import { clearRefreshCsrfToken, getRefreshCsrfToken } from '@shared/services/auth/csrfTokenService'
import { clearAccessToken } from '@shared/services/auth/tokenStoreService'

/**
 * A refresh got 401 `auth.token_revoked`, but the server kept the cookies and the CSRF cookie
 * did not change within the wait. The server keeps cookies only for a grace-window replay, so the
 * session family is still alive (another tab's rotation has not reached this tab yet, or a rotation
 * response was lost). This is transient: the session is not ended and the rejected cookie is not
 * replayed (#862).
 */
export class RefreshNotSettledError extends Error {
  /** Creates the error with a fixed, log-only message (never shown to users). */
  constructor() {
    super('Refresh token was rotated elsewhere; the rotated cookie has not arrived yet')
    this.name = 'RefreshNotSettledError'
  }
}

/**
 * The rejected cookie stayed unchanged past the server's reuse grace window: the rotation that
 * replaced it never reached this browser (e.g. a lost response), so this session cannot recover
 * here. Not an AxiosError, so `isSessionDead` treats it as dead (#862).
 */
class RefreshSessionLostError extends Error {
  /** Creates the error with a fixed, log-only message (never shown to users). */
  constructor() {
    super('Refresh cookie was rotated elsewhere and never arrived; session lost in this browser')
    this.name = 'RefreshSessionLostError'
  }
}

/**
 * After this long with the rejected cookie unchanged, the session counts as lost: the backend's
 * default reuse grace window (`AUTH_REFRESH_REUSE_GRACE`, 10 s) plus a 5 s buffer.
 */
const REJECTED_COOKIE_DEAD_AFTER_MS = 15_000
/** How long to wait for a rotation still in flight in another tab (well below the 10 s reuse grace window). */
const ROTATED_COOKIE_WAIT_MS = 1000
/** Poll interval while waiting for the rotated CSRF cookie. */
const ROTATED_COOKIE_POLL_MS = 50

/**
 * The CSRF cookie of the last refresh that ended "not settled", and when. The server rejected the
 * refresh token behind it, so this tab never sends it again (#862). Module state: the guarantee
 * holds per tab lifetime only; a reload or another tab can still send it once.
 */
let rejected: { csrf: string; at: number } | null = null

/**
 * Waits until the CSRF cookie no longer equals `sentCsrf` (another tab's rotation landed, or the
 * cookie was deleted) or the wait runs out. A single timer hard-caps the wait (raced against the
 * polling, which also checks the wall clock), so a throttled background tab does not hold the
 * cross-tab lock for long.
 * @param {string | null} sentCsrf - The CSRF token the failed attempt sent.
 * @returns {Promise<string | null>} The CSRF cookie after the wait (null if deleted).
 */
export async function waitForCookieChange(sentCsrf: string | null): Promise<string | null> {
  const deadline = Date.now() + ROTATED_COOKIE_WAIT_MS
  let timer: ReturnType<typeof setTimeout> | undefined
  let done = false
  const timeout = new Promise<void>((resolve) => {
    timer = setTimeout(resolve, ROTATED_COOKIE_WAIT_MS)
  })
  /**
   * Polls until the cookie changes, the deadline passes, or the hard timer fired.
   * @returns {Promise<void>} Resolves when polling stops.
   */
  const poll = async (): Promise<void> => {
    while (!done && Date.now() < deadline && getRefreshCsrfToken() === sentCsrf) {
      await new Promise((resolve) => setTimeout(resolve, ROTATED_COOKIE_POLL_MS))
    }
  }
  await Promise.race([timeout, poll()])
  done = true
  clearTimeout(timer)
  return getRefreshCsrfToken()
}

/**
 * Remembers `csrf` as rejected (now), or forgets the rejection after a successful refresh.
 * @param {string | null} csrf - The rejected CSRF cookie, or null to forget.
 */
export function setRejectedCookie(csrf: string | null): void {
  rejected = csrf === null ? null : { csrf, at: Date.now() }
}

/**
 * Throws if `sentCsrf` is the cookie a previous refresh was rejected with; otherwise returns.
 * @param {string | null} sentCsrf - The CSRF cookie about to be sent.
 * @throws {RefreshNotSettledError | RefreshSessionLostError} See `failForRejectedCookie`.
 */
export function assertCookieNotRejected(sentCsrf: string | null): void {
  if (rejected && sentCsrf === rejected.csrf) failForRejectedCookie(rejected)
}

/**
 * Called when the current cookie is the rejected one. Within the grace window (plus buffer) the
 * failure is transient. After it, the session is lost in this browser: end it locally by dropping
 * the JS-readable CSRF cookie and the access token, so neither the logout path (`POST /logout`
 * needs one of them) nor a reload's session restore sends the rejected cookie again.
 * @param {object} rejectedCookie - The remembered rejection.
 * @param {string} rejectedCookie.csrf - The rejected CSRF cookie.
 * @param {number} rejectedCookie.at - When it was rejected (epoch ms).
 * @returns {never} Always throws.
 * @throws {RefreshNotSettledError | RefreshSessionLostError} Transient, or dead.
 */
function failForRejectedCookie(rejectedCookie: { csrf: string; at: number }): never {
  if (Date.now() - rejectedCookie.at <= REJECTED_COOKIE_DEAD_AFTER_MS)
    throw new RefreshNotSettledError()
  rejected = null
  clearRefreshCsrfToken()
  clearAccessToken()
  throw new RefreshSessionLostError()
}
