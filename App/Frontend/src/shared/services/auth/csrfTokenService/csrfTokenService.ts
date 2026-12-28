import { AUTH_CSRF_COOKIE_NAME, AUTH_CSRF_HEADER_NAME } from '@shared/constants/api'

/**
 * Reads the double-submit CSRF token from its (deliberately JS-readable) cookie.
 * The token is not a credential on its own — it only has to match the HttpOnly
 * refresh cookie's embedded claim, which a cross-site page can neither read nor forge.
 * @returns {string | null} The CSRF token, or null when no session cookie was set.
 */
export function getRefreshCsrfToken(): string | null {
  const prefix = `${AUTH_CSRF_COOKIE_NAME}=`
  const entry = document.cookie.split('; ').find((cookie) => cookie.startsWith(prefix))
  return entry ? decodeURIComponent(entry.slice(prefix.length)) : null
}

/**
 * Builds the CSRF header for the refresh/logout endpoints.
 * @returns {Record<string, string>} `{ 'X-CSRF-TOKEN': token }`, or `{}` without a cookie.
 */
export function csrfHeaders(): Record<string, string> {
  const token = getRefreshCsrfToken()
  return token ? { [AUTH_CSRF_HEADER_NAME]: token } : {}
}

/**
 * Deletes the JS-readable CSRF cookie. Without it the HttpOnly refresh cookie is unusable (refresh and
 * logout need the header), so this ends a session locally without a server request.
 */
export function clearRefreshCsrfToken(): void {
  document.cookie = `${AUTH_CSRF_COOKIE_NAME}=; path=/; max-age=0`
}
