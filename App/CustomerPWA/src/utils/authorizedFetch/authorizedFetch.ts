/**
 * `fetch` for the customer PWA's authenticated endpoints: adds the bearer
 * token, and on a 401 refreshes the session via the HttpOnly cookie and
 * retries the request once (#996).
 *
 * - If another caller already replaced the token meanwhile, the request is
 *   retried with the current one, without a refresh.
 * - Concurrent 401s share one refresh (`refreshSession` is single-flight).
 * - A refresh that proves the session dead ends it locally, without a logout
 *   request (#1039); a transient failure (offline, 5xx) keeps the session.
 * The final response is always returned, so each service keeps its own error handling.
 */

import { endSessionForToken, getAuthSession } from '../authSession'
import { isSessionDead, refreshSession } from '../sessionRefresh'

/**
 * Sends the request with the given bearer token.
 * @param input - The request URL.
 * @param accessToken - The JWT access token.
 * @param init - Further fetch options; its headers are kept.
 * @returns The fetch Response.
 */
function send(input: string, accessToken: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers)
  headers.set('Authorization', `Bearer ${accessToken}`)
  return fetch(input, { ...init, headers })
}

/**
 * Performs an authenticated request.
 * @param input - The request URL.
 * @param accessToken - The authenticated account's JWT access token.
 * @param init - Further fetch options; its headers are kept. A body must be re-sendable (string/FormData).
 * @returns The fetch Response (of the retry, if one was made).
 */
export async function authorizedFetch(
  input: string,
  accessToken: string,
  init: RequestInit = {}
): Promise<Response> {
  const response = await send(input, accessToken, init)
  if (response.status !== 401) return response

  const current = getAuthSession().accessToken
  if (current !== accessToken) {
    // Refreshed by someone else meanwhile: retry with that token. Logged out: give up.
    return current ? send(input, current, init) : response
  }
  try {
    const fresh = await refreshSession()
    return await send(input, fresh, init)
  } catch (error) {
    if (isSessionDead(error)) endSessionForToken(accessToken)
    return response
  }
}
