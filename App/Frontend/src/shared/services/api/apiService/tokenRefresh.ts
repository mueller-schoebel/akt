import axios from 'axios'
import { AUTH_LOGIN, AUTH_LOGOUT, AUTH_REFRESH, AUTH_REGISTER } from '@shared/constants/api'
import { csrfHeaders, getRefreshCsrfToken } from '@shared/services/auth/csrfTokenService'
import { setAccessToken } from '@shared/services/auth/tokenStoreService'
import {
  assertCookieNotRejected,
  RefreshNotSettledError,
  setRejectedCookie,
  waitForCookieChange,
} from './refreshRace'

/** Auth endpoints whose own 401 must never trigger a token refresh (wrong password, dead refresh cookie). */
const NO_REFRESH_PATHS: readonly string[] = [AUTH_LOGIN, AUTH_REFRESH, AUTH_REGISTER, AUTH_LOGOUT]

/**
 * Checks whether a request targets an auth endpoint that is excluded from the refresh flow.
 * @param {string | undefined} url - The request URL (absolute or relative).
 * @returns {boolean} True if a 401 on this URL must be passed through untouched.
 */
export function isNoRefreshPath(url: string | undefined): boolean {
  return !!url && NO_REFRESH_PATHS.some((path) => url.includes(path))
}

/** In-flight refresh shared by concurrent callers, so N parallel 401s (or a StrictMode double-mount) trigger one refresh instead of N. */
let refreshInFlight: Promise<string> | null = null

/** Name of the cross-tab Web Lock serializing refreshes (the refresh cookie is shared by all tabs and rotated on every use). */
const REFRESH_LOCK_NAME = 'advent-auth-refresh'

/**
 * Runs `task` exclusively across all tabs of this origin when the Web Locks API exists,
 * otherwise just runs it. Needed because refresh-token rotation invalidates the old
 * cookie: two tabs refreshing at the same instant would present the same token.
 * @param {() => Promise<string>} task - The refresh request.
 * @returns {Promise<string>} The task's result.
 */
async function withRefreshLock(task: () => Promise<string>): Promise<string> {
  const locks = typeof navigator === 'undefined' ? undefined : navigator.locks
  return locks ? await locks.request(REFRESH_LOCK_NAME, task) : await task()
}

/**
 * One refresh request, reading the CSRF cookie fresh (another tab may have rotated it).
 * @param {string} apiBaseUrl - Base URL of the API.
 * @returns {Promise<string>} The new access token (also stored in memory).
 * @throws {Error} When there is no CSRF cookie, or the request fails.
 */
async function postRefresh(apiBaseUrl: string): Promise<string> {
  const csrf = csrfHeaders()
  if (Object.keys(csrf).length === 0) {
    throw new Error('No session to refresh')
  }
  const response = await axios.post(
    `${apiBaseUrl}${AUTH_REFRESH}`,
    {},
    { withCredentials: true, headers: csrf }
  )
  const newAccessToken: string = response.data.access_token
  setAccessToken(newAccessToken)
  return newAccessToken
}

/**
 * Error code of a 401 refresh response, if any.
 * @param {unknown} error - The error a refresh attempt failed with.
 * @returns {string | undefined} The `error_code` of a 401, otherwise undefined.
 */
function refresh401ErrorCode(error: unknown): string | undefined {
  if (!axios.isAxiosError(error) || error.response?.status !== 401) return undefined
  return (error.response.data as { error_code?: string } | undefined)?.error_code
}

/**
 * One refresh attempt plus the decision after a failure (#862). The rule: never re-send the
 * token the server rejected. Once the reuse grace window has passed, the server treats such a
 * replay as a stolen-token reuse and revokes the whole session family.
 * - The cookie is the one a previous attempt was rejected with: no request; transient, or (past the
 *   grace window) the session ends locally, see `failForRejectedCookie`.
 * - 401 `auth.token_revoked` / `auth.csrf_invalid` and the CSRF cookie now differs from the one sent:
 *   another tab rotated the session, so retry with the new cookie (at most `retriesLeft` times).
 * - 401 `auth.token_revoked` with the cookie kept but unchanged: wait briefly for another tab's
 *   rotation to land and retry with it. Otherwise remember the cookie as rejected and throw
 *   {@link RefreshNotSettledError} (transient: the server keeps cookies only while the family lives).
 * - Anything else (deleted cookie, other codes, `auth.session_expired`, `auth.csrf_invalid` with an
 *   unchanged cookie, network/5xx): rethrow.
 * @param {string} apiBaseUrl - Base URL of the API.
 * @param {number} retriesLeft - How many more requests a rotated cookie may trigger.
 * @returns {Promise<string>} The new access token.
 * @throws {unknown} The failure, or a {@link RefreshNotSettledError}.
 */
async function attemptRefresh(apiBaseUrl: string, retriesLeft: number): Promise<string> {
  const sentCsrf = getRefreshCsrfToken()
  assertCookieNotRejected(sentCsrf)
  try {
    const token = await postRefresh(apiBaseUrl)
    setRejectedCookie(null)
    return token
  } catch (error) {
    const errorCode = refresh401ErrorCode(error)
    if (errorCode !== 'auth.token_revoked' && errorCode !== 'auth.csrf_invalid') throw error
    let currentCsrf = getRefreshCsrfToken()
    if (currentCsrf === null) throw error
    if (currentCsrf === sentCsrf) {
      // A csrf_invalid with an unchanged cookie cannot resolve itself; the server never clears
      // cookies on it, so treating it as transient could loop forever.
      if (errorCode !== 'auth.token_revoked') throw error
      if (retriesLeft > 0) currentCsrf = await waitForCookieChange(sentCsrf)
      if (currentCsrf === null) throw error
    }
    if (currentCsrf !== sentCsrf && retriesLeft > 0)
      return attemptRefresh(apiBaseUrl, retriesLeft - 1)
    if (currentCsrf === sentCsrf) setRejectedCookie(sentCsrf)
    throw new RefreshNotSettledError()
  }
}

/**
 * Exchanges the HttpOnly refresh cookie for a new access token (and a rotated cookie)
 * and keeps the access token in memory. Concurrent callers share a single request.
 * @param {string} apiBaseUrl - Base URL of the API.
 * @returns {Promise<string>} The new access token.
 * @throws {Error} When there is no session cookie to refresh from, or the refresh request fails
 * (retried at most once, and only with a rotated cookie, see `attemptRefresh`).
 */
export function refreshAccessToken(apiBaseUrl: string): Promise<string> {
  if (!refreshInFlight) {
    refreshInFlight = withRefreshLock(() => attemptRefresh(apiBaseUrl, 1)).finally(() => {
      refreshInFlight = null
    })
  }
  return refreshInFlight
}

/**
 * Whether a failed refresh means the session is really over (the server rejected the
 * refresh token, or there is none) as opposed to a transient network/server problem.
 * @param {unknown} refreshError - The error the refresh attempt failed with.
 * @returns {boolean} True if the user must be logged out.
 */
export function isSessionDead(refreshError: unknown): boolean {
  if (refreshError instanceof RefreshNotSettledError) return false
  const status = axios.isAxiosError(refreshError) ? refreshError.response?.status : undefined
  return status === undefined
    ? !axios.isAxiosError(refreshError)
    : status === 401 || status === 403 || status === 422
}
