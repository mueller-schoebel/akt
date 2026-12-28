/**
 * Reads the JS-readable CSRF cookie of the customer session (#996).
 *
 * The backend sets `customer_csrf_refresh_token` (Path=/) next to the HttpOnly
 * refresh cookie; its value goes into the `X-CSRF-TOKEN` header of
 * `/session/refresh` and `/session/logout`. The admin app's cookie
 * `csrf_refresh_token` is a suffix of this name, so the name is matched
 * anchored (`split('; ')` + `startsWith`), never with `includes`.
 */

export const CUSTOMER_CSRF_COOKIE = 'customer_csrf_refresh_token'

/**
 * The CSRF token of the customer session, if the cookie exists.
 * @returns The cookie value, or null.
 */
export function getCustomerCsrfToken(): string | null {
  if (typeof document === 'undefined') return null
  const prefix = `${CUSTOMER_CSRF_COOKIE}=`
  const entry = document.cookie.split('; ').find((part) => part.startsWith(prefix))
  if (!entry) return null
  const value = entry.slice(prefix.length)
  return value ? decodeURIComponent(value) : null
}

/**
 * Drops the CSRF cookie locally, so neither a reload's restore nor a logout
 * sends a refresh cookie the server already rejected (#862). The HttpOnly
 * refresh cookie itself cannot be touched from JS.
 *
 * Mirrors the backend's attributes (`customer_auth_cookies.py`): host-only,
 * `Path=/`, `Secure` whenever the page is served over HTTPS (production sets
 * `JWT_COOKIE_SECURE`). A cookie is identified by name, host and path only, so
 * `SameSite` does not have to match for the deletion to apply.
 */
export function clearCustomerCsrfToken(): void {
  const secure = typeof location !== 'undefined' && location.protocol === 'https:' ? '; Secure' : ''
  document.cookie = `${CUSTOMER_CSRF_COOKIE}=; Path=/; Max-Age=0; SameSite=Strict${secure}`
}
