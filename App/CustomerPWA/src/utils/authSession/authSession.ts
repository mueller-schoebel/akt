/**
 * In-memory store of the customer PWA account session (#996).
 *
 * The access token and the account email live only in this module, never in
 * localStorage: the refresh token is an HttpOnly cookie, and a reload restores
 * the session through `/session/refresh` (see `sessionBootstrap`). Shared by
 * `useAuthToken` (React, via `useSyncExternalStore`) and the non-React helpers
 * (`authorizedFetch`, `sessionRefresh`, `logoutSession`).
 */

import { broadcastAuth } from '../authBroadcast'

/** localStorage key of the pre-#996 access token; only ever read once and removed now. */
export const LEGACY_TOKEN_KEY = 'customer-pwa:auth-token'
/** Every localStorage key of the pre-#996 session. */
export const LEGACY_STORAGE_KEYS: readonly string[] = [
  LEGACY_TOKEN_KEY,
  'customer-pwa:account-email',
  'customer-pwa:refresh-token',
]

/**
 * Fired on `window` after every change, so every `useAuthToken()` instance in
 * the tab (e.g. `AppHeader`, mounted above `<Routes>`) re-renders.
 */
export const AUTH_TOKEN_CHANGED_EVENT = 'customer-pwa:auth-token-changed'

/** Snapshot of the session. Replaced (never mutated) on every change. */
export interface AuthSessionState {
  accessToken: string | null
  email: string | null
  /** A startup restore via the refresh cookie is still running. */
  restoring: boolean
  /** The last logout could not reach the server; a reload may restore the session. */
  logoutFailed: boolean
}

const INITIAL_STATE: AuthSessionState = {
  accessToken: null,
  email: null,
  restoring: false,
  logoutFailed: false,
}

let state: AuthSessionState = INITIAL_STATE
/** Bumped on every local session end, so a refresh started before it cannot log back in. */
let generation = 0

/**
 * Replaces the state and notifies subscribers.
 * @param patch - The fields to change.
 */
function update(patch: Partial<AuthSessionState>): void {
  state = { ...state, ...patch }
  window.dispatchEvent(new Event(AUTH_TOKEN_CHANGED_EVENT))
}

/**
 * The current session snapshot (stable between changes).
 * @returns The session state.
 */
export function getAuthSession(): AuthSessionState {
  return state
}

/**
 * Subscribes to session changes in this tab.
 * @param listener - Called after every change.
 * @returns Unsubscribe function.
 */
export function subscribeAuthSession(listener: () => void): () => void {
  window.addEventListener(AUTH_TOKEN_CHANGED_EVENT, listener)
  return () => window.removeEventListener(AUTH_TOKEN_CHANGED_EVENT, listener)
}

/**
 * The current session generation; compare before applying an async result.
 * @returns The generation counter.
 */
export function getSessionGeneration(): number {
  return generation
}

/**
 * Stores a new access token (login, register or refresh).
 * @param accessToken - The access token.
 * @param email - The account email, if known; otherwise the current one is kept.
 */
export function setAuthSession(accessToken: string, email?: string | null): void {
  update({ accessToken, email: email ?? state.email, logoutFailed: false })
}

/**
 * Remembers the account email (e.g. learned from the contact GET).
 * @param email - The account email.
 */
export function setAuthEmail(email: string): void {
  update({ email })
}

/**
 * Marks whether the startup restore is still running.
 * @param restoring - True while it runs.
 */
export function setRestoring(restoring: boolean): void {
  if (state.restoring !== restoring) update({ restoring })
}

/**
 * Marks that the last logout could not reach the server.
 * @param logoutFailed - True to show the hint.
 */
export function setLogoutFailed(logoutFailed: boolean): void {
  update({ logoutFailed })
}

/** Ends the session locally (no request) and invalidates refreshes in flight. */
export function clearAuthSession(): void {
  generation += 1
  update({ accessToken: null, email: null, logoutFailed: false })
}

/**
 * Ends a session the server proved dead (no logout request, #1039) and tells
 * the other tabs, which share the dead cookie. Does nothing if a different
 * token is held by now: a late 401 for an old token must not log out a fresh login.
 * @param token - The access token whose session is dead; null for "whatever is held".
 * @returns True if the session was ended.
 */
export function endSessionForToken(token: string | null): boolean {
  if (token !== null && state.accessToken !== token) return false
  clearAuthSession()
  broadcastAuth('logout')
  return true
}

/** Test-only: back to a fresh, logged-out store. */
export function resetAuthSessionForTests(): void {
  state = INITIAL_STATE
  generation = 0
}
