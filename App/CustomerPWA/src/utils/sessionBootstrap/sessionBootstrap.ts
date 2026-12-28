/**
 * Startup of the customer session (#996), called once from `main.tsx`.
 *
 * Strict order:
 * 1. Legacy cleanup: a pre-#996 bundle kept the session in localStorage. All
 *    legacy keys are removed. If a legacy access token existed, the legacy
 *    `POST /account/logout` revokes it, its family and the legacy refresh token
 *    (sent in the body), retried once on a network failure. No marker is kept
 *    for a later retry: it would have to hold the token itself. A CSRF cookie
 *    still present afterwards is revoked via `/session/logout`. No restore
 *    follows (forced re-login, plan E8), else it could race the logout.
 * 2. Restore: only if the CSRF cookie exists, `/session/refresh`. Screens show a
 *    loading state meanwhile (`restoring`). A dead session ends locally; a
 *    transient failure (offline, 5xx, timeout) keeps the cookie and retries on `online`.
 * Afterwards: `online` retries a failed logout (while `logoutFailed`) or a failed
 * restore; cross-tab messages come from `authBroadcast`. While `logoutFailed`
 * is set, nothing restores the session the user asked to end.
 */

import {
  LEGACY_STORAGE_KEYS,
  LEGACY_TOKEN_KEY,
  clearAuthSession,
  endSessionForToken,
  getAuthSession,
  setLogoutFailed,
  setRestoring,
} from '../authSession'
import { getCustomerCsrfToken } from '../csrfCookie'
import { listenAuthBroadcast } from '../authBroadcast'
import { isSessionDead, refreshSession } from '../sessionRefresh'
import { revokeServerSession } from '../logoutSession'
import { customerSessionService } from '../../services/customerSessionService'

const LEGACY_REFRESH_TOKEN_KEY = 'customer-pwa:refresh-token'

let started: Promise<void> | null = null
let cleanups: Array<() => void> = []

/** What a pre-#996 bundle left in localStorage. */
interface LegacySession {
  existed: boolean
  accessToken: string | null
  refreshToken: string | null
}

/**
 * Removes every legacy key and returns what they held.
 * @returns The legacy session.
 */
function takeLegacySession(): LegacySession {
  const accessToken = localStorage.getItem(LEGACY_TOKEN_KEY)
  const refreshToken = localStorage.getItem(LEGACY_REFRESH_TOKEN_KEY)
  const existed = LEGACY_STORAGE_KEYS.some((key) => localStorage.getItem(key) !== null)
  LEGACY_STORAGE_KEYS.forEach((key) => localStorage.removeItem(key))
  return { existed, accessToken, refreshToken }
}

/**
 * Ends a legacy session server-side, best effort (see the module docs).
 * @param legacy - The legacy session.
 * @returns Resolves when done; never rejects.
 */
async function logoutLegacySession(legacy: LegacySession): Promise<void> {
  if (legacy.accessToken) {
    const sent = await customerSessionService.legacyLogout(legacy.accessToken, legacy.refreshToken)
    if (!sent) await customerSessionService.legacyLogout(legacy.accessToken, legacy.refreshToken)
  }
  if (getCustomerCsrfToken()) await revokeServerSession(null)
}

/**
 * Restores the session from the refresh cookie, if there is one, no token yet,
 * and no failed logout pending.
 * @returns Resolves once the attempt settled; never rejects.
 */
async function restoreFromCookie(): Promise<void> {
  const session = getAuthSession()
  if (session.accessToken || session.logoutFailed || !getCustomerCsrfToken()) return
  try {
    await refreshSession()
  } catch (error) {
    if (isSessionDead(error)) endSessionForToken(null)
  }
}

/**
 * Retries a logout that could not reach the server, while the cookie exists.
 * @returns Resolves once the attempt settled; never rejects.
 */
async function retryFailedLogout(): Promise<void> {
  if (!getAuthSession().logoutFailed) return
  if (!getCustomerCsrfToken() || (await revokeServerSession(null))) setLogoutFailed(false)
}

/**
 * Wires cross-tab messages and the reconnect retry.
 * @returns Function removing the listeners.
 */
function listen(): () => void {
  const stopBroadcast = listenAuthBroadcast((message) => {
    if (message === 'logout') {
      clearAuthSession()
      return
    }
    // A fresh login in another tab replaced the cookie a failed logout left behind.
    if (getAuthSession().logoutFailed) setLogoutFailed(false)
    void restoreFromCookie()
  })
  /** Retries a failed logout, or else a restore that failed while offline. */
  const onOnline = (): void => {
    void (getAuthSession().logoutFailed ? retryFailedLogout() : restoreFromCookie())
  }
  window.addEventListener('online', onOnline)
  return () => {
    stopBroadcast()
    window.removeEventListener('online', onOnline)
  }
}

/**
 * Runs the startup sequence once (idempotent, StrictMode-safe).
 * @returns Resolves when the restore settled; never rejects.
 */
export function initSession(): Promise<void> {
  if (started) return started
  cleanups.push(listen())
  const legacy = takeLegacySession()
  if (!legacy.existed && !getCustomerCsrfToken()) {
    started = Promise.resolve()
    return started
  }
  setRestoring(true)
  started = (async () => {
    try {
      if (legacy.existed) await logoutLegacySession(legacy)
      else await restoreFromCookie()
    } finally {
      setRestoring(false)
    }
  })()
  return started
}

/** Test-only: allow `initSession` to run again and drop its listeners. */
export function resetSessionBootstrapForTests(): void {
  cleanups.forEach((cleanup) => cleanup())
  cleanups = []
  started = null
}
