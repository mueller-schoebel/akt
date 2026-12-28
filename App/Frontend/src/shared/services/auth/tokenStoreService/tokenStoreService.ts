import { LS_KEYS_LEGACY_AUTH } from '@shared/constants/storage'

/** The JWT access token. Module state on purpose: never persisted, so XSS cannot read it from storage. */
let accessToken: string | null = null

/**
 * Returns the in-memory access token.
 * @returns {string | null} The access token, or null when logged out / not yet restored.
 */
export function getAccessToken(): string | null {
  return accessToken
}

/**
 * Stores the access token in memory.
 * @param {string} token - The JWT access token.
 */
export function setAccessToken(token: string): void {
  accessToken = token
}

/** Drops the in-memory access token. */
export function clearAccessToken(): void {
  accessToken = null
}

/**
 * One-time migration cleanup: removes the tokens and cached profile that releases
 * before AT-285 persisted in `localStorage`. Users with such a session simply
 * log in once more; the refresh cookie replaces it from then on.
 */
export function clearLegacyAuthStorage(): void {
  try {
    LS_KEYS_LEGACY_AUTH.forEach((key) => localStorage.removeItem(key))
  } catch {
    // Storage unavailable (private mode / blocked): nothing to clean up.
  }
}
