import { clearAccessToken } from '@shared/services/auth/tokenStoreService'

const CSRF_COOKIE = 'csrf_refresh_token'

/**
 * Simulates "an HttpOnly refresh cookie exists" for the silent session restore:
 * AuthProvider only calls `/api/auth/refresh` when the JS-readable CSRF cookie
 * is present. The (default or overridden) MSW refresh and profile handlers then
 * decide what the restored session looks like.
 */
export function seedRefreshSession(): void {
  document.cookie = `${CSRF_COOKIE}=test-csrf; path=/`
}

/** Removes the CSRF cookie and the in-memory access token between tests. */
export function resetSession(): void {
  document.cookie = `${CSRF_COOKIE}=; path=/; max-age=0`
  clearAccessToken()
}
