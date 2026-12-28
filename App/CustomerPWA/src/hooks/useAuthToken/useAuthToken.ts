/**
 * The customer PWA account session for React (#996).
 *
 * The access token lives only in memory (`utils/authSession`); the refresh
 * token is an HttpOnly cookie. Global (not per-org): a CustomerAccount is one
 * login spanning multiple orgs, unlike the per-org useWatchedNumbers storage.
 */

import { useCallback, useEffect, useSyncExternalStore } from 'react'
import { getTokenExpiry } from '../../utils/getTokenExpiry'
import {
  clearAuthSession,
  endSessionForToken,
  getAuthSession,
  setAuthEmail,
  setAuthSession,
  subscribeAuthSession,
} from '../../utils/authSession'
import { broadcastAuth } from '../../utils/authBroadcast'
import { logoutSession } from '../../utils/logoutSession'
import { isSessionDead, refreshSession } from '../../utils/sessionRefresh'

/** Refresh this long before the access token's `exp`. */
const REFRESH_AHEAD_MS = 60_000
/**
 * Minimum gap between two proactive refreshes. Guards a device clock running
 * ahead: there every fresh token already looks due, and without this gap the
 * hook would refresh in a loop until the rate limit answers.
 */
const MIN_PROACTIVE_GAP_MS = 30_000
/** Delays before retrying a proactive refresh that failed transiently. */
const RETRY_BACKOFF_MS = [30_000, 60_000, 120_000, 300_000]
/** Largest delay `setTimeout` accepts (~24.8 days); longer ones fire immediately. */
const MAX_TIMEOUT_MS = 2_147_483_647

/** When the last proactive refresh started (module state, shared by all hook instances). */
let lastProactiveRefreshAt = 0

/** Test-only: forget the last proactive refresh. */
export function resetProactiveRefreshForTests(): void {
  lastProactiveRefreshAt = 0
}

/** Return shape of {@link useAuthToken}. */
export interface UseAuthTokenResult {
  accessToken: string | null
  email: string | null
  /** The startup restore is still running: show a loading state, not the login. */
  restoring: boolean
  /** The last logout did not reach the server; a reload may restore the session. */
  logoutFailed: boolean
  setToken: (token: string, email?: string) => void
  rememberEmail: (email: string) => void
  /** Ends the session locally only (e.g. after the account was deleted). */
  clearToken: () => void
  /** Full logout: server revoke via `/session/logout` plus local clear. */
  logout: () => Promise<boolean>
}

/**
 * Silently refreshes the session shortly before the token expires, and again
 * when the app returns to the foreground (devices suspend timers in the
 * background). A dead session ends locally (and in the other tabs). A refresh
 * skipped by the minimum gap, or failed transiently (offline, 5xx), is
 * rescheduled, the latter with backoff.
 * @param token - The current access token, or null.
 */
function useProactiveRefresh(token: string | null): void {
  useEffect(() => {
    if (!token) return
    const expiry = getTokenExpiry(token)
    if (expiry === null) return

    let timeoutId: ReturnType<typeof setTimeout> | undefined
    let failures = 0
    let cancelled = false
    /**
     * Runs `schedule` again after a delay.
     * @param delayMs - The delay.
     */
    const wait = (delayMs: number) => {
      clearTimeout(timeoutId)
      timeoutId = setTimeout(schedule, Math.min(delayMs, MAX_TIMEOUT_MS))
    }
    /** Refreshes now (or after the minimum gap); a dead session ends, a transient failure retries. */
    const refresh = () => {
      const sinceLast = Date.now() - lastProactiveRefreshAt
      if (sinceLast < MIN_PROACTIVE_GAP_MS) {
        wait(MIN_PROACTIVE_GAP_MS - sinceLast)
        return
      }
      lastProactiveRefreshAt = Date.now()
      refreshSession().catch((error: unknown) => {
        if (cancelled) return
        if (isSessionDead(error)) {
          endSessionForToken(token)
          return
        }
        wait(RETRY_BACKOFF_MS[Math.min(failures, RETRY_BACKOFF_MS.length - 1)])
        failures += 1
      })
    }
    /** Refreshes if within the lead time, otherwise waits until it is. */
    const schedule = () => {
      const remaining = expiry - REFRESH_AHEAD_MS - Date.now()
      if (remaining <= 0) refresh()
      else wait(remaining)
    }
    /** Re-checks immediately when the app returns to the foreground. */
    const handleVisibilityChange = () => {
      if (document.visibilityState !== 'visible') return
      clearTimeout(timeoutId)
      schedule()
    }

    schedule()
    document.addEventListener('visibilitychange', handleVisibilityChange)
    return () => {
      cancelled = true
      clearTimeout(timeoutId)
      document.removeEventListener('visibilitychange', handleVisibilityChange)
    }
  }, [token])
}

/**
 * Reads the in-memory customer session and exposes its mutators.
 * @returns The current token, email, restore/logout state and mutators.
 */
export function useAuthToken(): UseAuthTokenResult {
  const session = useSyncExternalStore(subscribeAuthSession, getAuthSession)
  useProactiveRefresh(session.accessToken)

  const setToken = useCallback((token: string, accountEmail?: string) => {
    setAuthSession(token, accountEmail)
    broadcastAuth('login')
  }, [])

  // The Konto screen's contact GET reveals the address; keep it for the header.
  const rememberEmail = useCallback((accountEmail: string) => setAuthEmail(accountEmail), [])

  const clearToken = useCallback(() => {
    clearAuthSession()
    broadcastAuth('logout')
  }, [])

  return {
    accessToken: session.accessToken,
    email: session.email,
    restoring: session.restoring,
    logoutFailed: session.logoutFailed,
    setToken,
    rememberEmail,
    clearToken,
    logout: logoutSession,
  }
}
